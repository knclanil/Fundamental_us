import os,json
from pathlib import Path
from datetime import date,datetime,timedelta,timezone
from collections import Counter
from .model import CIK,TICKER,financial_rows,price_rows,key
from fundamentals.sec_client import SecClient

# table: (key columns, schema, partition, clustering)
TABLES={
'dm_company':('company_id','company_id:INTEGER,name:STRING',None,[]),
'dm_instrument':('instrument_id','instrument_id:INTEGER,company_id:INTEGER,ticker:STRING,currency:STRING',None,[]),
'dm_metric':('metric_id','metric_id:STRING,name:STRING,unit:STRING,instant:BOOLEAN',None,[]),
'dm_period':('period_id','period_id:STRING,company_id:INTEGER,period_type:STRING,period_end:DATE,fiscal_year:INTEGER,fiscal_period:STRING',None,['company_id']),
'ft_financials':('fact_id','fact_id:STRING,company_id:INTEGER,metric_id:STRING,period_end:DATE,value:BIGNUMERIC','period_end',['company_id','metric_id']),
'ft_period_fact':('link_id','link_id:STRING,period_id:STRING,metric_id:STRING,fact_id:STRING',None,['period_id']),
'ft_source_reference':('source_ref_id','source_ref_id:STRING,fact_id:STRING,provenance:STRING',None,['fact_id']),
'ft_daily_price':('instrument_id,trading_date','instrument_id:INTEGER,trading_date:DATE,open:FLOAT,high:FLOAT,low:FLOAT,close:FLOAT,adjusted_close:FLOAT,volume:INTEGER','trading_date',['instrument_id']),
'ft_corporate_action':('event_id','event_id:STRING,instrument_id:INTEGER,event_date:DATE,kind:STRING,value:FLOAT','event_date',['instrument_id'])}

class Store:
    def __init__(self):
        from google.cloud import bigquery as bq
        self.bq=bq; self.client=bq.Client(project=os.environ['GCP_PROJECT_ID'],location=os.environ['BIGQUERY_LOCATION']); self.dataset=self.client.project+'.'+os.environ['BIGQUERY_DATASET']; self.bytes=0; self.jobs=[]
        ds=self.client.get_dataset(self.dataset)
        if ds.default_table_expiration_ms is not None or ds.default_partition_expiration_ms is not None: raise RuntimeError('Production expiration enabled')
    def q(self,sql):
        job=self.client.query(sql,job_config=self.bq.QueryJobConfig(maximum_bytes_billed=100*1024**2)); rows=list(job.result()); self.bytes+=job.total_bytes_billed or 0; self.jobs.append(dict(job_id=job.job_id,bytes_billed=job.total_bytes_billed or 0,operation=sql.split()[0])); return rows,job.num_dml_affected_rows
    def ref(self,n): return f'`{self.dataset}.{n}`'
    def init(self):
        for n,(_,spec,part,cluster) in TABLES.items():
            schema=[self.bq.SchemaField(*x.split(':')) for x in spec.split(',')]; t=self.bq.Table(self.dataset+'.'+n,schema=schema)
            if part: t.time_partitioning=self.bq.TimePartitioning(type_='MONTH',field=part)
            if cluster: t.clustering_fields=cluster
            self.client.create_table(t,exists_ok=True)
            actual=self.client.get_table(t.reference)
            if actual.expires or (actual.time_partitioning and actual.time_partitioning.expiration_ms): raise RuntimeError('Table expiration enabled: '+n)
    def merge(self,n,rows):
        if not rows:return 0
        keys,spec,part,_=TABLES[n]; keys=keys.split(','); cols=[x.split(':')[0] for x in spec.split(',')]
        if len({tuple(r[k] for k in keys) for r in rows})!=len(rows):raise ValueError('Duplicate staging keys')
        import uuid
        stage=self.dataset+'._pilot_'+uuid.uuid4().hex
        t=self.bq.Table(stage,schema=[self.bq.SchemaField(*x.split(':')) for x in spec.split(',')]); t.expires=datetime.now(timezone.utc)+timedelta(hours=2)
        self.client.create_table(t)
        try:
            self.client.load_table_from_json(rows,stage,job_config=self.bq.LoadJobConfig(schema=t.schema,write_disposition='WRITE_TRUNCATE')).result()
            on=' AND '.join(f'T.{k}=S.{k}' for k in keys)
            if part:
                dates=[r[part] for r in rows]; on+=f" AND T.{part} BETWEEN DATE '{min(dates)}' AND DATE '{max(dates)}'"
            non=[c for c in cols if c not in keys]; update=''
            if non:
                differences=[(f'(T.{c} IS NULL AND S.{c} IS NOT NULL OR T.{c} IS NOT NULL AND S.{c} IS NULL OR ABS(T.{c}-S.{c})>0.000001)' if n=='ft_daily_price' and c in ('open','high','low','close','adjusted_close') else f'T.{c} IS DISTINCT FROM S.{c}') for c in non]
                update=' WHEN MATCHED AND ('+' OR '.join(differences)+') THEN UPDATE SET '+','.join(f'{c}=S.{c}' for c in non)
            _,changed=self.q(f'MERGE {self.ref(n)} T USING `{stage}` S ON {on}{update} WHEN NOT MATCHED THEN INSERT ({",".join(cols)}) VALUES ({",".join("S."+c for c in cols)})')
            return changed or 0
        finally:self.client.delete_table(stage,not_found_ok=True)
    def views(self):
        r=self.ref
        base=f'SELECT p.company_id,p.period_type,p.period_end,p.fiscal_year,p.fiscal_period,m.name AS metric,m.unit,f.value FROM {r("ft_period_fact")} l JOIN {r("dm_period")} p USING(period_id) JOIN {r("dm_metric")} m USING(metric_id) JOIN {r("ft_financials")} f ON l.fact_id=f.fact_id'
        self.q(f'CREATE OR REPLACE VIEW {r("vw_financial_latest")} AS {base}')
        from .expanded import CATALOG, SKIP
        from .industry import EXTENSIONS
        catalog={**CATALOG,**{n:v for group in EXTENSIONS.values() for n,v in group.items()}}
        for name,kind,metrics in [('income_statement','annual',['revenue','gross_profit','operating_income','net_income','eps_basic','eps_diluted']),('income_statement','quarterly',['revenue','gross_profit','operating_income','net_income','eps_basic','eps_diluted']),('balance_sheet','annual',['assets','liabilities','equity','cash','current_assets','current_liabilities','long_term_debt','short_term_debt']),('balance_sheet','quarterly',['assets','liabilities','equity','cash','current_assets','current_liabilities','long_term_debt','short_term_debt']),('cash_flow','annual',['operating_cash_flow','capex']),('cash_flow','quarterly',['operating_cash_flow','capex'])]:
            metrics += [n for n,(_,g,_) in catalog.items() if g==name and n not in SKIP]
            if name=='balance_sheet': metrics += ['liabilities_noncurrent','liabilities_and_stockholders_equity']
            values=','.join("'"+m+"'" for m in metrics); self.q(f'CREATE OR REPLACE VIEW {r("vw_"+name+"_"+kind)} AS SELECT * FROM {r("vw_financial_latest")} WHERE period_type=\'{kind}\' AND metric IN ({values})')
        self.q(f'CREATE OR REPLACE VIEW {r("vw_company_daily_prices")} AS SELECT i.ticker,p.* FROM {r("ft_daily_price")} p JOIN {r("dm_instrument")} i USING(instrument_id)')
        self.q(f'''CREATE OR REPLACE VIEW {r("vw_financial_ttm")} AS SELECT company_id,period_end,metric,unit,ttm_value AS value FROM (SELECT *,SUM(value) OVER w AS ttm_value,COUNT(*) OVER w AS n,LAG(period_end,3) OVER (PARTITION BY company_id,metric,unit ORDER BY period_end) AS first_end FROM {r("vw_financial_latest")} WHERE period_type='quarterly' AND metric IN ('revenue','gross_profit','operating_income','net_income','operating_cash_flow','capex') WINDOW w AS (PARTITION BY company_id,metric,unit ORDER BY period_end ROWS BETWEEN 3 PRECEDING AND CURRENT ROW)) WHERE n=4 AND DATE_DIFF(period_end,first_end,DAY) BETWEEN 250 AND 300''')
        self.q(f"""CREATE OR REPLACE VIEW {r('vw_financial_ratios')} AS
        WITH p AS (SELECT company_id,period_type,period_end,fiscal_year,fiscal_period,
        MAX(IF(metric='revenue',value,NULL)) revenue,MAX(IF(metric='gross_profit',value,NULL)) gross_profit,
        MAX(IF(metric='operating_income',value,NULL)) operating_income,MAX(IF(metric='net_income',value,NULL)) net_income,
        MAX(IF(metric='operating_cash_flow',value,NULL)) ocf,MAX(IF(metric='capex',value,NULL)) capex,
        MAX(IF(metric='current_assets',value,NULL)) ca,MAX(IF(metric='current_liabilities',value,NULL)) cl
        FROM {r('vw_financial_latest')} GROUP BY 1,2,3,4,5)
        SELECT *,ocf-ABS(capex) free_cash_flow,ca-cl working_capital,SAFE_DIVIDE(ca,cl) current_ratio,
        SAFE_DIVIDE(gross_profit,revenue) gross_margin,SAFE_DIVIDE(operating_income,revenue) operating_margin,
        SAFE_DIVIDE(net_income,revenue) net_margin FROM p""")
    def audit(self):
        out={}
        queries=[f"SELECT '{n}' AS table_name, COUNT(*) AS n, COUNT(*)-COUNT(DISTINCT TO_JSON_STRING(STRUCT({keys}))) AS duplicates FROM {self.ref(n)}" for n,(keys,*_) in TABLES.items()]
        for row in self.q(' UNION ALL '.join(queries))[0]:
            n=row.table_name
            out[n]=dict(rows=row.n,duplicates=row.duplicates,reported_bytes=self.client.get_table(self.dataset+'.'+n).num_bytes)
            if row.duplicates:raise RuntimeError('Duplicate production keys: '+n)
        return out

def main():
    import yfinance as yf

    today=date.today(); start=today.replace(year=today.year-2) if not (today.month==2 and today.day==29) else today.replace(year=today.year-2,day=28)
    evidence=Path('pilot-evidence'); evidence.mkdir(exist_ok=True); report={'as_of':str(today),'price_start':str(start)}
    try:
        from .universe import UNIVERSE, combine
        from .expanded import CATALOG, SKIP
        from .earnings import EarningsRecovery
        import pandas as pd
        client=SecClient(os.environ['SEC_USER_AGENT'])
        from .identity import verify, merged_facts
        registry=client.tickers()
        report["cik_verification"]={}
        batches=[]; recovery=[]; report['companies']={}; report['normalizer_diagnostics']=[]
        report['missing_by_period']=[]; report['q4_missing']=[]; report['metric_coverage']=[]; report['yahoo_recovery']=[]
        for ticker,(cik,industry) in UNIVERSE.items():
            info=report['companies'][ticker]={'industry':industry,'cik':cik}
            try:
                identity=verify(client,ticker,cik,registry,today)
                report['cik_verification'][ticker]=identity
                payload,accessions=merged_facts(client,identity)
                company_id=int(identity['historical_ciks'][0]) if identity['historical_ciks'] else cik
                info['company_id']=company_id
                identity['company_id']=company_id
                loaders=[EarningsRecovery(client,int(c),today) for c in [identity['active_cik']]+identity['historical_ciks']]
                def eps_loader(end,metric):
                    for loader in loaders:
                        found=loader.get(end,metric)
                        if found: return dict(found,filing_cik=f'{loader.cik:010d}')
                    return None
                stock=yf.Ticker(ticker)
                data=financial_rows(payload,today,report['normalizer_diagnostics'],recovery,expanded=True,cik=cik,ticker=ticker,eps_loader=eps_loader,accession_ciks=accessions if identity['historical_ciks'] else None,company_id=company_id,yahoo_stock=stock,yahoo_report=report['yahoo_recovery'])
                info['earnings_errors']=[e for loader in loaders for e in loader.errors]
                info['earnings_attempts']=[e for loader in loaders for e in loader.attempts]
                data['dm_company']=[dict(company_id=company_id,name=payload['entityName'])]
                data['dm_instrument']=[dict(instrument_id=company_id,company_id=company_id,ticker=ticker,currency='USD')]
                frame=stock.history(start=str(start),end=str(today),auto_adjust=False,actions=True,raise_errors=True)
                data['ft_daily_price'],data['ft_corporate_action']=price_rows(frame,start,today-timedelta(days=1),cik=company_id)
                coverage=Counter(p['period_type'] for p in data['dm_period'])
                info.update(coverage=dict(coverage),price_rows=len(data['ft_daily_price']))
                if coverage['annual']!=5 or coverage['quarterly']!=20 or info['price_rows']<480:
                    raise ValueError('Insufficient period or price coverage')
                names={m['metric_id']:m['name'] for m in data['dm_metric']}
                from fundamentals.normalize import TAGS
                from .industry import EXTENSIONS, applicable
                for p in data['dm_period']:
                    present={names[l['metric_id']] for l in data['ft_period_fact'] if l['period_id']==p['period_id']}
                    candidates=(set(CATALOG)|set(TAGS)|set(EXTENSIONS.get(industry,{})))-SKIP
                    missing={m:('NOT_APPLICABLE' if not applicable(industry,m) else 'UNRESOLVED') for m in sorted(candidates-present)}
                    report['metric_coverage'].extend(dict(ticker=ticker,period_end=p['period_end'],period_type=p['period_type'],metric=m,status='PRESENT' if m in present else missing[m]) for m in sorted(candidates))
                    report['missing_by_period'].append(dict(ticker=ticker,period_end=p['period_end'],period_type=p['period_type'],missing=missing))
                    if p['fiscal_period']=='Q4':
                        report['q4_missing'].extend(dict(ticker=ticker,period_end=p['period_end'],metric=m) for m in ('eps_basic','eps_diluted','liabilities_noncurrent','liabilities_and_stockholders_equity') if m not in present and applicable(industry,m))
                batches.append(data); info['status']='STAGED'
            except Exception as exc:
                report['cik_verification'].setdefault(ticker,{'status':'VERIFICATION_FAILED','error':str(exc) if isinstance(exc,ValueError) else type(exc).__name__})
                info.update(status='FAILED',error_type=type(exc).__name__,error=str(exc) if isinstance(exc,ValueError) else type(exc).__name__)
        pd.DataFrame(recovery).to_csv(evidence/'recovered_metrics.csv',index=False)
        report['q4_recovery']=recovery
        pd.DataFrame(report['metric_coverage']).to_csv(evidence/'metric_coverage.csv',index=False)
        pd.DataFrame([e for r in report['yahoo_recovery'] for e in r['events']]).to_csv(evidence/'yahoo_reconciliation.csv',index=False)
        report['hybrid_completeness']={k:sum(r[k] for r in report['yahoo_recovery']) for k in ('eligible','covered_before','covered_after')}
        (evidence/'hybrid_completeness.json').write_text(json.dumps(report['hybrid_completeness'],indent=2))
        report['yahoo_counts']=dict(Counter(e['status'] for r in report['yahoo_recovery'] for e in r['events']))
        report['completeness_counts']=dict(Counter(r['status'] for r in report['metric_coverage']))
        if len(batches)!=len(UNIVERSE): raise RuntimeError('One or more companies failed acquisition; no publishing')
        data=combine(batches,TABLES)
        report['coverage']=dict(Counter(p['period_type'] for p in data['dm_period']))
        report['price_rows']=len(data['ft_daily_price'])
        store=Store(); store.init(); report['first_merge']={n:store.merge(n,data[n]) for n in TABLES}; report['replay_merge']={n:store.merge(n,data[n]) for n in TABLES} if os.getenv('PILOT_REPLAY','1')=='1' else {}; report['replay_executed']=bool(report['replay_merge'])
        if any(report['replay_merge'].values()):raise RuntimeError('Replay changed rows')
        store.views(); report['tables']=store.audit()
        views=('vw_financial_latest','vw_financial_ttm','vw_income_statement_annual','vw_income_statement_quarterly','vw_balance_sheet_annual','vw_balance_sheet_quarterly','vw_cash_flow_annual','vw_cash_flow_quarterly','vw_company_daily_prices')
        report['view_counts']={r.view_name:r.n for r in store.q(' UNION ALL '.join(f"SELECT '{v}' AS view_name, COUNT(*) AS n FROM {store.ref(v)}" for v in views))[0]}
        report['balance_checks']= [dict(r) for r in store.q(f"""SELECT company_id,period_type,period_end, MAX(IF(metric='assets',value,NULL))-MAX(IF(metric='liabilities',value,NULL))-COALESCE(MAX(IF(metric='equity_including_nci',value,NULL)),MAX(IF(metric='equity',value,NULL))+COALESCE(MAX(IF(metric='noncontrolling_interest',value,NULL)),0))-COALESCE(MAX(IF(metric='redeemable_nci',value,NULL)),0) AS residual FROM {store.ref('vw_financial_latest')} GROUP BY company_id,period_type,period_end ORDER BY period_end""")[0]]
        report['query_bytes_billed']=store.bytes; report['query_jobs']=store.jobs; report['routine_query_target_met']=store.bytes<200*1024**2
        if any(r['residual'] is None or r['residual'] != 0 for r in report['balance_checks']): report['balance_review_required']=True
        report['status']='PARTIAL_FIVE_COMPANY_PILOT' if report['q4_missing'] or report.get('balance_review_required') or any(p['missing'] for p in report['missing_by_period']) else 'PASS_FIVE_COMPANY_PILOT'
    except Exception as exc:
        report['status']='FAILED'; report['error_type']=type(exc).__name__;
        if isinstance(exc,ValueError): report['validation_error']=str(exc)
        raise
    finally:
        (evidence/'cik_verification.json').write_text(json.dumps(report.get('cik_verification',{}),indent=2,default=str))
        (evidence/'report.json').write_text(json.dumps(report,indent=2,default=str)); print(json.dumps(report,indent=2,default=str))
if __name__=='__main__':main()
