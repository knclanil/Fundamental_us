"""Warehouse metadata, bounded extraction, append-only research snapshots."""
import os,json,hashlib
from pathlib import Path
import pandas as pd
import numpy as np
from .engine import analyze,REGISTRY,finite,div,dcf
from .job import queries
from .monitor import memberships,events

def metadata_queries(r):
    yield 'USA',f'''WITH i AS (SELECT company_id,instrument_id,ticker FROM {r('v52_dm_instrument')} WHERE currency='USD' QUALIFY COUNT(*) OVER(PARTITION BY company_id)=1), h AS (SELECT ticker,ANY_VALUE(sector) industry FROM {r('market_holdings_current')} WHERE location='United States' AND UPPER(asset_class)='EQUITY' AND sector IS NOT NULL GROUP BY ticker HAVING COUNT(DISTINCT sector)=1), p AS (SELECT instrument_id,trading_date,close,adjusted_close FROM {r('v52_ft_daily_price')} WHERE trading_date>=DATE_SUB(CURRENT_DATE(),INTERVAL 120 DAY) QUALIFY COUNT(*) OVER(PARTITION BY instrument_id,trading_date)=1) SELECT CAST(i.company_id AS STRING) company_id,i.ticker,c.name,h.industry,p.trading_date price_date,p.close price,SAFE_DIVIDE(p.adjusted_close,LAG(p.adjusted_close,63) OVER(PARTITION BY i.instrument_id ORDER BY p.trading_date))-1 return_3m FROM i JOIN {r('v52_dm_company')} c USING(company_id) LEFT JOIN h USING(ticker) LEFT JOIN p USING(instrument_id) QUALIFY ROW_NUMBER() OVER(PARTITION BY i.company_id ORDER BY p.trading_date DESC)=1'''
    yield 'India',f'''WITH p AS (SELECT entity_id,trading_date,close,adjusted_close FROM {r('ind_current_ft_company_daily_price')} WHERE CAST(trading_date AS DATE)>=DATE_SUB(CURRENT_DATE(),INTERVAL 120 DAY) QUALIFY ROW_NUMBER() OVER(PARTITION BY entity_id,trading_date ORDER BY retrieved DESC,source)=1) SELECT CAST(c.id AS STRING) company_id,c.symbol ticker,c.name,c.industry,p.trading_date price_date,p.close price,SAFE_DIVIDE(p.adjusted_close,LAG(p.adjusted_close,63) OVER(PARTITION BY c.id ORDER BY p.trading_date))-1 return_3m FROM {r('ind_current_dm_company')} c LEFT JOIN p ON c.id=p.entity_id QUALIFY ROW_NUMBER() OVER(PARTITION BY c.id ORDER BY p.trading_date DESC)=1'''

def enrich(x):
    x=x.copy(); x['gross_margin']=x.gross/x.revenue.where(x.revenue>0);x['net_margin']=x.income/x.revenue.where(x.revenue>0);x['fcf_margin']=x.fcf/x.revenue.where(x.revenue>0);x['current_ratio']=x.current_assets/x.current_liabilities.where(x.current_liabilities>0);x['debt_assets']=x.debt/x.assets.where(x.assets>0);x['margin_change']=x.operating_margin-x.prior_margin
    x['lifecycle']=np.select([(x.revenue_growth>0)&(x.margin_change>0),(x.revenue_growth<0)&(x.margin_change<0),x.revenue_growth.notna()&x.margin_change.notna()],['Improving','Deteriorating','Mixed'],default='Insufficient evidence')
    x['graham_discount']=1-x.price/x.graham.where(x.graham>0);x['lynch_discount']=1-x.price/x.lynch.where(x.lynch>0)
    x['reverse_dcf_growth']=[reverse(a,b,c,d,p) if v and e else np.nan for a,b,c,d,p,v,e in zip(x.nopat,x.net_claims,x.shares,x.roic,x.price,x.bridge_verified,x.eligible)]
    return x

def reverse(nopat,claims,shares,roic,price):
    if not all(map(finite,[nopat,claims,shares,roic,price])) or min(roic,price,shares)<=0:return np.nan
    # Scan for unique crossing; DCF growth need not be monotone when ROIC < WACC.
    grid=np.linspace(0,min(.30,roic*.999),301);vals=[dcf(nopat,claims,shares,g,roic,.11)-price for g in grid];roots=[]
    for a,b,fa,fb in zip(grid[:-1],grid[1:],vals[:-1],vals[1:]):
        if finite(fa) and finite(fb) and fa*fb<0:
            for _ in range(40):
                m=(a+b)/2;fm=dcf(nopat,claims,shares,m,roic,.11)-price
                if fa*fm<=0:b=m
                else:a=m;fa=fm
            roots.append((a+b)/2)
    return roots[0] if len(roots)==1 else np.nan

VIEWS={'investment_overview':'TRUE','business_quality':'quality IS NOT NULL','financial_strength':'interest_coverage IS NOT NULL','capital_efficiency':'roic IS NOT NULL','cash_flow_quality':'fcf IS NOT NULL','intrinsic_valuation':'graham IS NOT NULL OR lynch IS NOT NULL OR dcf_base IS NOT NULL','valuation_scenarios':'dcf_base IS NOT NULL','economic_moat':"moat != 'Unknown'",'industry_leadership':'revenue_rank IS NOT NULL','fundamental_lifecycle':"lifecycle != 'Insufficient evidence'",'market_alignment':"market_alignment != 'Unknown'",'investment_opportunities':"classification != 'Unclassified'",'fundamental_data_coverage':'TRUE'}

def persist(c,ds,x,run_id):
    from google.cloud import bigquery as bq
    # Explicit opt-in; immutable daily/run snapshots, no destructive migrations.
    table=ds+'.investment_snapshots';z=x.copy();z['run_id']=run_id;z['as_of']=pd.to_datetime(z.as_of).dt.date;z['period_end']=pd.to_datetime(z.period_end).dt.date
    z=z.replace([np.inf,-np.inf],np.nan)
    # Atomic load with deterministic job ID; retry does not append twice.
    c.load_table_from_dataframe(z,table,job_id='investment_'+hashlib.sha256(run_id.encode()).hexdigest()[:32],job_config=bq.LoadJobConfig(write_disposition='WRITE_APPEND',schema_update_options=['ALLOW_FIELD_ADDITION'])).result()
    for name,where in VIEWS.items():
        c.query(f'CREATE OR REPLACE VIEW `{ds}.vw_{name}` AS SELECT * FROM (SELECT * FROM `{table}` QUALIFY DENSE_RANK() OVER(ORDER BY as_of DESC,run_id DESC)=1) WHERE {where}').result()

def main():
    from google.cloud import bigquery as bq
    project=os.environ['GCP_PROJECT_ID'];ds=os.environ['BIGQUERY_DATASET'];ds=ds if '.' in ds else project+'.'+ds;c=bq.Client(project=project,location=os.getenv('BIGQUERY_LOCATION') or None);remaining=int(os.getenv('INVESTMENT_QUERY_BUDGET_MIB','2048'))*2**20
    def read(qs):
        nonlocal remaining
        frames=[]
        for market,sql in qs:
            dry=c.query(sql,job_config=bq.QueryJobConfig(dry_run=True,use_query_cache=False));cap=max(80*2**20,int(dry.total_bytes_processed or 0)+80*2**20)
            if cap>remaining:raise RuntimeError('Investment query budget exceeded')
            remaining-=cap;f=pd.DataFrame([dict(r.items()) for r in c.query(sql,job_config=bq.QueryJobConfig(maximum_bytes_billed=cap)).result()]);f['market']=market;f['company_id']=f.company_id.astype(str);frames.append(f)
        return pd.concat(frames,ignore_index=True)
    ref=lambda n:f'`{ds}.{n}`';raw=read(queries(ref));meta=read(metadata_queries(ref));today=pd.Timestamp.utcnow().date().isoformat();meta['price']=pd.to_numeric(meta.price,errors='coerce').where((pd.Timestamp(today)-pd.to_datetime(meta.price_date)).dt.days.between(0,7));meta['return_3m']=pd.to_numeric(meta.return_3m,errors='coerce').where(meta.price.notna());meta['relative_3m']=meta.return_3m-meta.groupby('market').return_3m.transform('mean');meta['per_share_verified']=False;meta['bridge_verified']=False
    # Only independently certified inputs can enable valuation. Never auto-certify from ticker matching.
    cert=Path('investment_intelligence/valuation_certifications.csv')
    if cert.exists():
        v=pd.read_csv(cert,dtype={'company_id':str});v=v[v.valid_until>=today];meta=meta.drop(columns=['per_share_verified','bridge_verified']).merge(v[['market','company_id','per_share_verified','bridge_verified']],how='left',validate='one_to_one');
        for k in ['per_share_verified','bridge_verified']:meta[k]=meta[k].astype(str).str.lower().eq('true')
    x=enrich(analyze(raw[raw.frequency.str.lower().eq("annual")],meta,today));out=Path('investment-output');out.mkdir(exist_ok=True);prev=out/'opportunities.csv';old=pd.read_csv(prev,dtype={'company_id':str}) if prev.exists() else x.iloc[:0];
    if x.empty or set(x.market)!={'USA','India'}:raise RuntimeError('Incomplete market snapshot')
    history=out/'events.csv';e=pd.DataFrame(events(old,x,today),columns=['market','company_id','watchlist','event','as_of']);e=pd.concat([pd.read_csv(history,dtype={'company_id':str}),e],ignore_index=True).drop_duplicates() if history.exists() else e;e.to_csv(history,index=False)
    pd.DataFrame(sorted(memberships(x)),columns=['market','company_id','watchlist']).to_csv(out/'watchlists.csv',index=False);x.to_csv(prev,index=False);x[['market','company_id','coverage','missing_inputs']].to_csv(out/'coverage.csv',index=False)
    from .history import calculate
    hist=calculate(raw)
    for market,g in hist.groupby('market'):
        g.to_parquet(out/f'history-{market}.parquet',index=False,compression='zstd')
    meta[['market','company_id','ticker','name','industry']].to_csv(out/'history-identities.csv',index=False)
    if os.getenv('INVESTMENT_ENABLE_WRITES')=='true':persist(c,ds,x,os.environ['GITHUB_RUN_ID'])
    (out/'report.json').write_text(json.dumps({'as_of':today,'companies':len(x),'quality_available':int(x.quality.notna().sum()),'valuation_available':int(x.dcf_base.notna().sum()),'vintage':'LATEST_NOT_PIT','query_budget_remaining':remaining,'peer_basis':'reported sector proxy in USA; India source industry; market relative return vs covered equal-weight universe'},indent=2))
if __name__=='__main__':main()
