"""Resumable acquisition into validated binary shadow tables; legacy tables untouched."""
import os,json,base64,time
from datetime import date,timedelta
from pathlib import Path
from .run import Store,TABLES
from .storage_v52 import KEYS,migrate
from .universe import UNIVERSE,combine
from .model import financial_rows,price_rows
from .identity import verify,merged_facts
from .price_recovery import acquire_prices, DeferredPriceError
from fundamentals.sec_client import SecClient
from .maintenance_v71 import fingerprint

RUN_BUDGET = 4*1024**3
SOFT_BUDGET = 2*1024**3

class QueryBudgetReached(RuntimeError):
    pass

class ExpansionStore(Store):
    def q(self,sql):
        # Reserve a conservative maximum before every query, including failed jobs.
        cap=getattr(self,"run_budget",RUN_BUDGET)-self.bytes
        if cap<10*1024**2: raise QueryBudgetReached("Run query budget reached")
        job=self.client.query(sql,job_config=self.bq.QueryJobConfig(maximum_bytes_billed=cap))
        self.bytes+=cap
        try:
            rows=list(job.result())
        except Exception as exc:
            # Keep reservation if billing is unknown; never hide unrelated errors.
            if job.total_bytes_billed is not None:self.bytes-=cap-job.total_bytes_billed
            if "query exceeded limit for bytes billed" in str(exc).lower():
                raise QueryBudgetReached(str(exc)) from exc
            raise
        if job.total_bytes_billed is not None: self.bytes-=cap-job.total_bytes_billed
        if hasattr(self, "jobs"):
            self.jobs.append(dict(job_id=getattr(job,"job_id",None),bytes_billed=job.total_bytes_billed,operation=sql.split()[0],target=sql.split()[1] if sql.startswith("MERGE ") else None))
        return rows,job.num_dml_affected_rows
    def ref(self,n):
        from .market_v60 import SCHEMA
        return super().ref('v52_'+n if (n in TABLES and n not in SCHEMA) or n.startswith('vw_') else n)
    def merge_binary(self,n,rows):
        if not rows:return 0
        keys,spec,part,_=TABLES[n]; cols=[x.split(':')[0] for x in spec.split(',')]
        import uuid
        from datetime import datetime,timezone
        stage=self.dataset+'._v521_'+uuid.uuid4().hex
        schema=[self.bq.SchemaField(c,'BYTES' if c in KEYS else t) for c,t in (x.split(':') for x in spec.split(','))]
        table=self.bq.Table(stage,schema=schema); table.expires=datetime.now(timezone.utc)+timedelta(hours=2)
        self.client.create_table(table)
        try:
            self.client.load_table_from_json([binary_row(r) for r in rows],stage,job_config=self.bq.LoadJobConfig(schema=schema)).result()
            on=' AND '.join('T.'+k+'=S.'+k for k in keys.split(','))
            if part: on+=f" AND T.{part} BETWEEN DATE '{min(r[part] for r in rows)}' AND DATE '{max(r[part] for r in rows)}'"
            non=[c for c in cols if c not in keys.split(',')]
            update=' WHEN MATCHED AND ('+' OR '.join(f'T.{c} IS DISTINCT FROM S.{c}' for c in non)+') THEN UPDATE SET '+','.join(f'{c}=S.{c}' for c in non) if non else ''
            return self.q(f'MERGE {self.ref(n)} T USING `{stage}` S ON {on}{update} WHEN NOT MATCHED THEN INSERT ({",".join(cols)}) VALUES ({",".join("S."+c for c in cols)})')[1]
        finally:self.client.delete_table(stage,not_found_ok=True)
    def merge_batch_atomic(self, data):
        """Stage all tables, estimate each MERGE, then commit as one transaction."""
        import uuid
        from datetime import datetime, timezone
        stages=[]; statements=[]
        try:
            for n in TABLES:
                rows=data[n]
                if not rows: continue
                keys,spec,part,_=TABLES[n]; cols=[x.split(':')[0] for x in spec.split(',')]
                stage=self.dataset+'._v521_'+uuid.uuid4().hex
                schema=[self.bq.SchemaField(c,'BYTES' if c in KEYS else t) for c,t in (x.split(':') for x in spec.split(','))]
                table=self.bq.Table(stage,schema=schema); table.expires=datetime.now(timezone.utc)+timedelta(hours=2)
                self.client.create_table(table); stages.append(stage)
                self.client.load_table_from_json([binary_row(r) for r in rows],stage,job_config=self.bq.LoadJobConfig(schema=schema)).result()
                on=' AND '.join('T.'+k+'=S.'+k for k in keys.split(','))
                if part: on+=f" AND T.{part} BETWEEN DATE '{min(r[part] for r in rows)}' AND DATE '{max(r[part] for r in rows)}'"
                non=[c for c in cols if c not in keys.split(',')]
                update=' WHEN MATCHED AND ('+' OR '.join(f'T.{c} IS DISTINCT FROM S.{c}' for c in non)+') THEN UPDATE SET '+','.join(f'{c}=S.{c}' for c in non) if non else ''
                statements.append(f'MERGE {self.ref(n)} T USING `{stage}` S ON {on}{update} WHEN NOT MATCHED THEN INSERT ({",".join(cols)}) VALUES ({",".join("S."+c for c in cols)})')
            if not statements:return
            mib=1024**2
            estimate=0
            for sql in statements:
                job=self.client.query(sql,job_config=self.bq.QueryJobConfig(dry_run=True,use_query_cache=False))
                if job.total_bytes_processed is None:raise QueryBudgetReached('Unknown batch cost')
                estimate+=max(20*mib,((job.total_bytes_processed+mib-1)//mib)*mib)
            if estimate+40*mib>getattr(self,'run_budget',RUN_BUDGET)-self.bytes:
                raise QueryBudgetReached(f'Atomic batch preflight requires {estimate+40*mib} bytes including checkpoint reserve')
            self.q('BEGIN TRANSACTION;\n'+';\n'.join(statements)+';\nCOMMIT TRANSACTION;')
        finally:
            for stage in stages:self.client.delete_table(stage,not_found_ok=True)

    def storage_guard(self):
        total=sum(self.client.get_table(t.reference).num_bytes or 0 for t in self.client.list_tables(self.dataset) if t.table_type=='TABLE')
        if total>int(4.5*1024**3):raise RuntimeError('Storage guard reached')
        return total

def binary_row(row):
    return {k:base64.b64encode(bytes.fromhex(v)).decode() if k in KEYS else v for k,v in row.items()}

def candidates(payload):
    fields=payload['fields']; result={}
    for values in payload['data']:
        r=dict(zip(fields,values)); ticker=r['ticker'].upper(); cik=int(r['cik'])
        if r['exchange'] not in ('NYSE','Nasdaq','NYSE American','NYSEAMERICAN'):continue
        if ticker not in result:result[ticker]=cik
    return result

def count_result(result):
    return int(result[0][0][0])

def main(store=None):
    import yfinance as yf
    store=store or ExpansionStore(); evidence=Path('pilot-evidence'); evidence.mkdir(exist_ok=True)
    report={'status':'RUNNING','companies':{},'target':3000,'run_budget_bytes':RUN_BUDGET,'soft_budget_bytes':SOFT_BUDGET}
    try:
        report['storage_bytes']=store.storage_guard()
        # Never recreate a shadow table once expansion has begun.
        for n in TABLES:store.client.get_table(store.dataset+'.v52_'+n)
        state=store.ref('etl_v521_universe')
        store.q(f'CREATE TABLE IF NOT EXISTS {state} (ticker STRING,cik INT64,market_cap FLOAT64,status STRING,attempts INT64,error STRING)')
        store.q(f'ALTER TABLE {state} ADD COLUMN IF NOT EXISTS next_retry_at TIMESTAMP')
        store.q(f'ALTER TABLE {state} ADD COLUMN IF NOT EXISTS last_refresh_at TIMESTAMP')
        store.q(f'ALTER TABLE {state} ADD COLUMN IF NOT EXISTS financial_fingerprint STRING')
        fingerprints={r[0]:r[1] for r in store.q(f'SELECT ticker,financial_fingerprint FROM {state}')[0]}
        client=SecClient(os.environ['SEC_USER_AGENT']); registry=client.tickers()
        listed=candidates(client.get_json('https://www.sec.gov/files/company_tickers_exchange.json'))
        from .etf_universe import load_holdings, select_members, publish_members
        holdings, source, refresh_error = load_holdings(date.today())
        members, unmatched = select_members(holdings, listed)
        report.update(universe_source=source, refresh_error=refresh_error,
                      holdings_tickers=len(holdings), unmatched=unmatched)
        selected = publish_members(store, members, report)
        report['selected']=len(selected)
        report['ranking_remaining']=0
        report['target_shortfall']=max(0,3000-len(selected))
        deferred={r[0] for r in store.q(f'SELECT ticker FROM {state} WHERE next_retry_at>CURRENT_TIMESTAMP()')[0]}
        pending=sorted((r for r in selected if r.status!='ACQUIRED' and r.ticker not in deferred),key=lambda r:(r.attempts,r.ticker))
        due={r[0] for r in store.q(f"SELECT ticker FROM {state} WHERE status='ACQUIRED' AND (last_refresh_at IS NULL OR last_refresh_at<TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY))")[0]}
        pending += sorted((r for r in selected if r.ticker in due and r.ticker not in deferred),key=lambda r:r.ticker)
        report['refresh_due']=len(due)
        report['deferred']=sorted(deferred)
        report['acquired_before_batch']=sum(r.status=='ACQUIRED' for r in selected)
        report['acquired_after_batch']=report['acquired_before_batch']
        report['batches']=[]
        today=date.today(); start=today-timedelta(days=731)
        deadline=time.monotonic()+90*60
        for offset in range(0,len(pending),100):
            if time.monotonic()>=deadline or store.bytes>=getattr(store,'financial_soft_budget',SOFT_BUDGET):break
            store.storage_guard()
            batch=pending[offset:offset+100]; data=[]; statuses=[]
            for r in batch:
                if time.monotonic()>=deadline:break
                try:
                    identity=verify(client,r.ticker,r.cik,registry,today); payload,acc=merged_facts(client,identity)
                    cid=int(identity['historical_ciks'][0]) if identity['historical_ciks'] else r.cik
                    UNIVERSE.setdefault(r.ticker,(r.cik,'general'))
                    digest=fingerprint(payload,acc)
                    unchanged=r.status=='ACQUIRED' and fingerprints.get(r.ticker)==digest
                    d={n:[] for n in TABLES} if unchanged else financial_rows(payload,today,expanded=True,cik=r.cik,ticker=r.ticker,company_id=cid,accession_ciks=acc if identity['historical_ciks'] else None)
                    d['dm_company']=[dict(company_id=cid,name=payload['entityName'])]; d['dm_instrument']=[dict(instrument_id=cid,company_id=cid,ticker=r.ticker,currency='USD')]
                    if not unchanged and not d['ft_financials']:raise ValueError('Empty financials')
                    try:
                        d['ft_daily_price'],d['ft_corporate_action']=acquire_prices(yf.Ticker(r.ticker.replace('.','-')),start,today,cid)
                    except DeferredPriceError as exc:
                        d['ft_daily_price']=[]; d['ft_corporate_action']=[]
                        data.append(d)
                        statuses.append(dict(ticker=r.ticker,status='PRICE_DEFERRED',market_cap=None,error=str(exc)[:1000]))
                        report['companies'][r.ticker]='FINANCIALS_STAGED_PRICE_DEFERRED'
                        continue
                    data.append(d); statuses.append(dict(ticker=r.ticker,status='ACQUIRED',market_cap=None,error=None,financial_fingerprint=digest));report['companies'][r.ticker]='UNCHANGED_FINANCIALS' if unchanged else 'STAGED'
                except Exception as exc:statuses.append(dict(ticker=r.ticker,status='ACQUIRE_ERROR',market_cap=None,error=f'{type(exc).__name__}: {exc}'[:1000]));report['companies'][r.ticker]=f'{type(exc).__name__}: {exc}'[:1000]
            if data:
                combined=combine(data,TABLES)
                store.merge_batch_atomic(combined)
    
            refresh={r.ticker for r in batch if r.status=='ACQUIRED'}
            for row in statuses:
                if row['ticker'] in refresh and row['status']!='ACQUIRED':row['status']='REFRESH_ERROR'
            if statuses:apply_status(store,statuses)
            acquired=sum(r['status']=='ACQUIRED' and r['ticker'] not in refresh for r in statuses)
            report['acquired_after_batch']+=acquired
            report['batches'].append(dict(attempted=len(statuses),acquired=acquired,refreshed=sum(r['status']=='ACQUIRED' and r['ticker'] in refresh for r in statuses),refresh_errors=sum(r['status']=='REFRESH_ERROR' for r in statuses),query_bytes_billed=store.bytes))
            report['status']='BACKFILL'
            (evidence/'expansion_v523.json').write_text(json.dumps(report,indent=2))
        report['status']='BACKFILL_COMPLETE' if report['acquired_after_batch']==len(selected) and not report.get('identity_conflict_count') else 'BACKFILL'
        if report.get('identity_conflict_count'): report['identity_reconciliation_required']=True
        if store.bytes< int(1.5*1024**3):store.views()
        report['storage_bytes_after']=store.storage_guard()
    except QueryBudgetReached as exc:
        report.update(status='BACKFILL',stop_reason='QUERY_BUDGET',budget_detail=str(exc),atomic_batch_publication=True,checkpoint_replay_possible=True)
        report['storage_bytes_after']=store.storage_guard()
    except Exception as exc:report.update(status='FAILED',error=str(exc));raise
    finally:
        report['query_jobs']=store.jobs;report['query_bytes_billed']=store.bytes;(evidence/'expansion_v523.json').write_text(json.dumps(report,indent=2))

def apply_status(store,rows):
    import uuid
    from datetime import datetime,timezone
    name=store.dataset+'._status_'+uuid.uuid4().hex
    schema=[store.bq.SchemaField(k,t) for k,t in [('ticker','STRING'),('status','STRING'),('market_cap','FLOAT'),('error','STRING'),('financial_fingerprint','STRING')]]
    table=store.bq.Table(name,schema=schema);table.expires=datetime.now(timezone.utc)+timedelta(hours=2);store.client.create_table(table)
    try:
        store.client.load_table_from_json(rows,name,job_config=store.bq.LoadJobConfig(schema=schema)).result()
        store.q(f'MERGE {store.ref("etl_v521_universe")} T USING `{name}` S ON T.ticker=S.ticker WHEN MATCHED THEN UPDATE SET status=IF(S.status=\'REFRESH_ERROR\',T.status,S.status),last_refresh_at=IF(S.status=\'ACQUIRED\',CURRENT_TIMESTAMP(),T.last_refresh_at),financial_fingerprint=COALESCE(S.financial_fingerprint,T.financial_fingerprint),market_cap=COALESCE(S.market_cap,T.market_cap),attempts=T.attempts+1,error=S.error,next_retry_at=IF(S.status=\'ACQUIRED\',NULL,TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 12 HOUR))')
    finally:store.client.delete_table(name,not_found_ok=True)

if __name__=='__main__':main()
