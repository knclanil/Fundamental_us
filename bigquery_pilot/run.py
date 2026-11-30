import os,json
from pathlib import Path
from datetime import date,datetime,timedelta,timezone
from collections import Counter
from .model import CIK,TICKER,financial_rows,price_rows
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
        self.bq=bq; self.client=bq.Client(project=os.environ['GCP_PROJECT_ID'],location=os.environ['BIGQUERY_LOCATION']); self.dataset=self.client.project+'.'+os.environ['BIGQUERY_DATASET']; self.bytes=0
        ds=self.client.get_dataset(self.dataset)
        if ds.default_table_expiration_ms is not None or ds.default_partition_expiration_ms is not None: raise RuntimeError('Production expiration enabled')
    def q(self,sql):
        job=self.client.query(sql,job_config=self.bq.QueryJobConfig(maximum_bytes_billed=100*1024**2)); rows=list(job.result()); self.bytes+=job.total_bytes_billed or 0; return rows,job.num_dml_affected_rows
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
                update=' WHEN MATCHED AND ('+' OR '.join(f'T.{c} IS DISTINCT FROM S.{c}' for c in non)+') THEN UPDATE SET '+','.join(f'{c}=S.{c}' for c in non)
            _,changed=self.q(f'MERGE {self.ref(n)} T USING `{stage}` S ON {on}{update} WHEN NOT MATCHED THEN INSERT ({",".join(cols)}) VALUES ({",".join("S."+c for c in cols)})')
            return changed or 0
        finally:self.client.delete_table(stage,not_found_ok=True)
    def views(self):
        r=self.ref
        base=f'SELECT p.company_id,p.period_type,p.period_end,p.fiscal_year,p.fiscal_period,m.name AS metric,m.unit,f.value FROM {r("ft_period_fact")} l JOIN {r("dm_period")} p USING(period_id) JOIN {r("dm_metric")} m USING(metric_id) JOIN {r("ft_financials")} f ON l.fact_id=f.fact_id'
        self.q(f'CREATE OR REPLACE VIEW {r("vw_financial_latest")} AS {base}')
        for name,kind,metrics in [('income_statement','annual',['revenue','gross_profit','operating_income','net_income','eps_basic','eps_diluted']),('income_statement','quarterly',['revenue','gross_profit','operating_income','net_income','eps_basic','eps_diluted']),('balance_sheet','annual',['assets','liabilities','equity','cash','current_assets','current_liabilities','long_term_debt','short_term_debt']),('balance_sheet','quarterly',['assets','liabilities','equity','cash','current_assets','current_liabilities','long_term_debt','short_term_debt']),('cash_flow','annual',['operating_cash_flow','capex']),('cash_flow','quarterly',['operating_cash_flow','capex'])]:
            values=','.join("'"+m+"'" for m in metrics); self.q(f'CREATE OR REPLACE VIEW {r("vw_"+name+"_"+kind)} AS SELECT * FROM {r("vw_financial_latest")} WHERE period_type=\'{kind}\' AND metric IN ({values})')
        self.q(f'CREATE OR REPLACE VIEW {r("vw_company_daily_prices")} AS SELECT i.ticker,p.* FROM {r("ft_daily_price")} p JOIN {r("dm_instrument")} i USING(instrument_id)')
        self.q(f'''CREATE OR REPLACE VIEW {r("vw_financial_ttm")} AS SELECT company_id,period_end,metric,unit,ttm_value AS value FROM (SELECT *,SUM(value) OVER w AS ttm_value,COUNT(*) OVER w AS n,LAG(period_end,3) OVER (PARTITION BY company_id,metric,unit ORDER BY period_end) AS first_end FROM {r("vw_financial_latest")} WHERE period_type='quarterly' AND metric IN ('revenue','gross_profit','operating_income','net_income','operating_cash_flow','capex') WINDOW w AS (PARTITION BY company_id,metric,unit ORDER BY period_end ROWS BETWEEN 3 PRECEDING AND CURRENT ROW)) WHERE n=4 AND DATE_DIFF(period_end,first_end,DAY) BETWEEN 250 AND 300''')
    def audit(self):
        out={}
        for n,(keys,*_) in TABLES.items():
            row=self.q(f'SELECT COUNT(*) AS n, COUNT(*)-COUNT(DISTINCT TO_JSON_STRING(STRUCT({keys}))) AS duplicates FROM {self.ref(n)}')[0][0]
            out[n]=dict(rows=row.n,duplicates=row.duplicates,reported_bytes=self.client.get_table(self.dataset+'.'+n).num_bytes)
            if row.duplicates:raise RuntimeError('Duplicate production keys: '+n)
        return out

def main():
    import yfinance as yf
    from pymongo import MongoClient
    today=date.today(); start=today.replace(year=today.year-2) if not (today.month==2 and today.day==29) else today.replace(year=today.year-2,day=28)
    evidence=Path('pilot-evidence'); evidence.mkdir(exist_ok=True); report={'as_of':str(today),'price_start':str(start)}
    try:
        # Read only, compare existing normalized Mongo coverage; SEC is canonical for this pilot.
        try:
            with MongoClient(os.environ['MONGODB_URI'],serverSelectionTimeoutMS=10000) as mongo:
                db=mongo[os.getenv('MONGODB_DATABASE','maketdata')]; report['mongo_counts']={n:db[n].count_documents({'cik':{'$in':[CIK,str(CIK),f'{CIK:010d}']}},maxTimeMS=10000) for n in ('financial_annual','financial_quarterly')}
        except Exception as exc:report['mongo_audit_error']=type(exc).__name__
        payload=SecClient(os.environ['SEC_USER_AGENT']).company_facts(CIK)
        report['normalizer_diagnostics']=[]
        data=financial_rows(payload,today,report['normalizer_diagnostics']); data['dm_company']=[dict(company_id=CIK,name=payload['entityName'])]; data['dm_instrument']=[dict(instrument_id=CIK,company_id=CIK,ticker=TICKER,currency='USD')]
        frame=yf.Ticker(TICKER).history(start=str(start),end=str(today),auto_adjust=False,actions=True,raise_errors=True)
        data['ft_daily_price'],data['ft_corporate_action']=price_rows(frame,start,today-timedelta(days=1))
        coverage=Counter(p['period_type'] for p in data['dm_period']); report['coverage']=dict(coverage); report['price_rows']=len(data['ft_daily_price'])
        if coverage['annual']<5 or coverage['quarterly']<16 or report['price_rows']<480:raise RuntimeError('Insufficient pilot coverage; no publishing')
        store=Store(); store.init(); report['first_merge']={n:store.merge(n,data[n]) for n in TABLES}; report['replay_merge']={n:store.merge(n,data[n]) for n in TABLES}
        if any(report['replay_merge'].values()):raise RuntimeError('Replay changed rows')
        store.views(); report['tables']=store.audit()
        report['view_counts']={}
        for view in ('vw_financial_latest','vw_financial_ttm','vw_income_statement_annual','vw_income_statement_quarterly','vw_balance_sheet_annual','vw_balance_sheet_quarterly','vw_cash_flow_annual','vw_cash_flow_quarterly','vw_company_daily_prices'):
            report['view_counts'][view]=store.q(f'SELECT COUNT(*) AS n FROM {store.ref(view)}')[0][0].n
        report['balance_checks']= [dict(r) for r in store.q(f"""SELECT period_type,period_end, MAX(IF(metric='assets',value,NULL))-MAX(IF(metric='liabilities',value,NULL))-MAX(IF(metric='equity',value,NULL)) AS residual FROM {store.ref('vw_financial_latest')} GROUP BY period_type,period_end ORDER BY period_end""")[0]]
        report['query_bytes_billed']=store.bytes
        report['status']='PASS_TECHNICAL_PILOT'
    except Exception as exc:
        report['status']='FAILED'; report['error_type']=type(exc).__name__;
        if isinstance(exc,ValueError): report['validation_error']=str(exc)
        raise
    finally:
        (evidence/'report.json').write_text(json.dumps(report,indent=2,default=str)); print(json.dumps(report,indent=2,default=str))
if __name__=='__main__':main()
