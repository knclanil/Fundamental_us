"""Resumable acquisition into validated binary shadow tables; legacy tables untouched."""
import os,json,base64,math
from datetime import date,timedelta
from pathlib import Path
from .run import Store,TABLES
from .storage_v52 import KEYS,migrate
from .universe import UNIVERSE,combine
from .model import financial_rows,price_rows
from .identity import verify,merged_facts
from fundamentals.sec_client import SecClient

class ExpansionStore(Store):
    def q(self,sql):
        # Reserve a conservative maximum before every query, including failed jobs.
        cap=512*1024**2
        if self.bytes+cap>2*1024**3: raise RuntimeError('Run query budget reached')
        job=self.client.query(sql,job_config=self.bq.QueryJobConfig(maximum_bytes_billed=cap))
        self.bytes+=cap
        rows=list(job.result()); self.bytes-=cap-(job.total_bytes_billed or 0)
        return rows,job.num_dml_affected_rows
    def ref(self,n):
        return super().ref('v52_'+n if n in TABLES or n.startswith('vw_') else n)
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

def main():
    import yfinance as yf
    store=ExpansionStore(); evidence=Path('pilot-evidence'); evidence.mkdir(exist_ok=True)
    report={'status':'RUNNING','companies':{},'target':3000}
    try:
        report['storage_bytes']=store.storage_guard()
        # Never recreate a shadow table once expansion has begun.
        for n in TABLES:store.client.get_table(store.dataset+'.v52_'+n)
        state=store.ref('etl_v521_universe')
        store.q(f'CREATE TABLE IF NOT EXISTS {state} (ticker STRING,cik INT64,market_cap FLOAT64,status STRING,attempts INT64,error STRING)')
        client=SecClient(os.environ['SEC_USER_AGENT']); registry=client.tickers()
        listed=candidates(client.get_json('https://www.sec.gov/files/company_tickers_exchange.json'))
        existing={r.ticker for r in store.q(f'SELECT ticker FROM {state}')[0]}
        new=[dict(ticker=t,cik=c,status='PENDING_RANK',attempts=0) for t,c in listed.items() if t not in existing]
        if new:store.client.load_table_from_json(new,store.dataset+'.etl_v521_universe').result()
        pending=store.q(f"SELECT ticker,cik FROM {state} WHERE status='PENDING_RANK' OR (status='RANK_ERROR' AND attempts<3) ORDER BY attempts,ticker LIMIT 250")[0]
        # Ranking updates are batched through a load job, not individual DML.
        ranked=[]
        for r in pending:
            try:
                info=yf.Ticker(r.ticker.replace('.','-')).get_info(); cap=float(info.get('marketCap') or 0)
                eligible=info.get('quoteType')=='EQUITY' and info.get('country')=='United States' and math.isfinite(cap) and cap>0
                ranked.append(dict(ticker=r.ticker,status='RANKED' if eligible else 'EXCLUDED',market_cap=cap if eligible else None,error=None))
            except Exception as exc:ranked.append(dict(ticker=r.ticker,status='RANK_ERROR',market_cap=None,error=type(exc).__name__))
        if ranked:apply_status(store,ranked)
        remaining=count_result(store.q(f"SELECT COUNT(*) n FROM {state} WHERE status='PENDING_RANK' OR (status='RANK_ERROR' AND attempts<3)"))
        report['ranking_remaining']=remaining
        if remaining:report['status']='RANKING';return
        selected=store.q(f"SELECT ticker,cik,status,attempts FROM {state} WHERE status IN ('RANKED','ACQUIRED','ACQUIRE_ERROR') QUALIFY ROW_NUMBER() OVER(PARTITION BY cik ORDER BY market_cap DESC,ticker)=1 ORDER BY market_cap DESC,ticker LIMIT 3000")[0]
        report['selected']=len(selected)
        if len(selected)<3000:raise RuntimeError('Fewer than 3000 ranked eligible companies')
        batch=sorted((r for r in selected if r.status!='ACQUIRED'),key=lambda r:r.attempts)[:50]; data=[]; statuses=[]; today=date.today(); start=today-timedelta(days=731)
        for r in batch:
            try:
                identity=verify(client,r.ticker,r.cik,registry,today); payload,acc=merged_facts(client,identity)
                cid=int(identity['historical_ciks'][0]) if identity['historical_ciks'] else r.cik
                UNIVERSE.setdefault(r.ticker,(r.cik,'general'))
                d=financial_rows(payload,today,expanded=True,cik=r.cik,ticker=r.ticker,company_id=cid,accession_ciks=acc if identity['historical_ciks'] else None)
                d['dm_company']=[dict(company_id=cid,name=payload['entityName'])]; d['dm_instrument']=[dict(instrument_id=cid,company_id=cid,ticker=r.ticker,currency='USD')]
                frame=yf.Ticker(r.ticker.replace('.','-')).history(start=str(start),end=str(today),auto_adjust=False,actions=True,raise_errors=True)
                d['ft_daily_price'],d['ft_corporate_action']=price_rows(frame,start,today,cik=cid)
                if not d['ft_financials'] or not d['ft_daily_price']:raise ValueError('Empty financials or prices')
                data.append(d); statuses.append(dict(ticker=r.ticker,status='ACQUIRED',market_cap=None,error=None));report['companies'][r.ticker]='STAGED'
            except Exception as exc:statuses.append(dict(ticker=r.ticker,status='ACQUIRE_ERROR',market_cap=None,error=type(exc).__name__));report['companies'][r.ticker]=type(exc).__name__
        if data:
            combined=combine(data,TABLES)
            for n in TABLES:store.merge_binary(n,combined[n])
            store.views()
        if statuses:apply_status(store,statuses)
        report['acquired_before_batch']=sum(r.status=='ACQUIRED' for r in selected)
        report['status']='BACKFILL' if batch else 'BACKFILL_COMPLETE'
    except Exception as exc:report.update(status='FAILED',error=str(exc));raise
    finally:
        report['query_bytes_billed']=store.bytes;(evidence/'expansion_v521.json').write_text(json.dumps(report,indent=2))

def apply_status(store,rows):
    import uuid
    from datetime import datetime,timezone
    name=store.dataset+'._status_'+uuid.uuid4().hex
    schema=[store.bq.SchemaField(k,t) for k,t in [('ticker','STRING'),('status','STRING'),('market_cap','FLOAT'),('error','STRING')]]
    table=store.bq.Table(name,schema=schema);table.expires=datetime.now(timezone.utc)+timedelta(hours=2);store.client.create_table(table)
    try:
        store.client.load_table_from_json(rows,name,job_config=store.bq.LoadJobConfig(schema=schema)).result()
        store.q(f'MERGE {store.ref("etl_v521_universe")} T USING `{name}` S ON T.ticker=S.ticker WHEN MATCHED THEN UPDATE SET status=S.status,market_cap=COALESCE(S.market_cap,T.market_cap),attempts=T.attempts+1,error=S.error')
    finally:store.client.delete_table(name,not_found_ok=True)

if __name__=='__main__':main()
