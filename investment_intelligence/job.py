"""Bounded read-only annual warehouse extraction; metadata certification is explicit."""
import os,json,argparse
from pathlib import Path
import pandas as pd
from .engine import REGISTRY,analyze

def queries(ref):
    us=','.join(repr(v[0]) for v in REGISTRY.values() if v[0]); ind=','.join(repr(v[1]) for v in REGISTRY.values() if v[1])
    p,m,l,f=[ref('v52_'+n) for n in ('dm_period','dm_metric','ft_period_fact','ft_financials')]
    yield 'USA',f"SELECT DISTINCT p.company_id,p.period_end,p.period_type frequency,'' statement,m.name metric,m.unit,f.value FROM {l} l JOIN {p} p ON l.period_id=p.period_id JOIN {m} m ON l.metric_id=m.metric_id JOIN {f} f ON l.fact_id=f.fact_id WHERE f.period_end BETWEEN DATE '1900-01-01' AND CURRENT_DATE() AND p.period_end=f.period_end AND p.company_id=f.company_id AND m.name IN ({us})"
    f,m,p,u,r,s=[ref('ind_current_'+n) for n in ('ft_financials','dm_metric','dm_period','dm_unit','ft_source_reference','dm_snapshot')]
    yield 'India',f"SELECT DISTINCT company_id,period_end,frequency,statement,metric,unit,value FROM (SELECT f.company_id,SAFE_CAST(p.period_end AS DATE) period_end,p.frequency,m.statement,m.label metric,u.code unit,SAFE_CAST(f.value_text AS BIGNUMERIC) value FROM {f} f JOIN {m} m ON f.metric_id=m.id JOIN {p} p ON f.period_id=p.id JOIN {u} u ON f.unit_id=u.id JOIN {r} r ON f.id=r.fact_id JOIN {s} s ON r.snapshot_id=s.id WHERE s.status='COMPLETE' AND m.label IN ({ind}) QUALIFY DENSE_RANK() OVER(PARTITION BY f.company_id,m.statement,m.label,p.frequency,p.period_end ORDER BY s.id DESC)=1) WHERE period_end<=CURRENT_DATE()"

def main():
    p=argparse.ArgumentParser();p.add_argument('--metadata',required=True);p.add_argument('--facts');p.add_argument('--out',default='investment-output');p.add_argument('--as-of',default=pd.Timestamp.utcnow().date().isoformat());a=p.parse_args();out=Path(a.out);out.mkdir(exist_ok=True,parents=True)
    meta=pd.read_csv(a.metadata,dtype={'company_id':str});
    for k in ['per_share_verified','bridge_verified']:meta[k]=meta[k].astype(str).str.lower().eq('true')
    for k in ['price','relative_3m']:meta[k]=pd.to_numeric(meta[k],errors='coerce')
    if a.facts:raw=pd.read_csv(a.facts,dtype={'company_id':str},keep_default_na=False)
    else:
        from google.cloud import bigquery as bq
        project=os.environ['GCP_PROJECT_ID'];ds=os.environ['BIGQUERY_DATASET'];ds=ds if '.' in ds else project+'.'+ds
        c=bq.Client(project=project,location=os.environ.get('BIGQUERY_LOCATION') or None);frames=[];remaining=int(os.getenv('INVESTMENT_QUERY_BUDGET_MIB','1024'))*2**20
        for market,sql in queries(lambda n:f'`{ds}.{n}`'):
            dry=c.query(sql,job_config=bq.QueryJobConfig(dry_run=True,use_query_cache=False));cap=max(80*2**20,int(dry.total_bytes_processed or 0)+80*2**20)
            if cap>remaining:raise RuntimeError('Query budget exceeded')
            remaining-=cap;j=c.query(sql,job_config=bq.QueryJobConfig(maximum_bytes_billed=cap,use_query_cache=False));f=pd.DataFrame([dict(r.items()) for r in j.result()]);f['market']=market;frames.append(f)
        raw=pd.concat(frames);raw['company_id']=raw.company_id.astype(str)
    x=analyze(raw[raw.frequency.str.lower().eq("annual")] if "frequency" in raw else raw,meta,a.as_of);x.to_csv(out/'opportunities.csv',index=False)
    x[['market','company_id','missing_inputs','coverage']].to_csv(out/'coverage.csv',index=False)
    (out/'report.json').write_text(json.dumps({'companies':len(x),'quality_available':int(x.quality.notna().sum()),'dcf_available':int(x.dcf_base.notna().sum()),'as_of':a.as_of,'vintage':'LATEST_NOT_PIT'},indent=2))
if __name__=='__main__':main()
