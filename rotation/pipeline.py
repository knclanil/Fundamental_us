"""Read existing warehouse through the sweep budget; publish a single portable snapshot."""
import json, os, tempfile
from pathlib import Path
import pandas as pd
from .engine import calculate,score,BENCHMARKS
from global_core.market_registry import exposures
from bigquery_pilot.market_v60 import ASSETS,SECTORS,FACTORS

def run(store):
    d=store.dataset
    rows=store.q(f'SELECT ticker,trading_date,adjusted_close FROM `{d}.ft_asset_daily_price` WHERE adjusted_close>0')[0]
    us=pd.DataFrame([tuple(r) for r in rows],columns=['ticker','date','price'])
    rows=store.q(f'''SELECT i.code,i.name,i.category,CAST(p.trading_date AS DATE),p.close FROM `{d}.ind_current_ft_index_daily_price` p JOIN `{d}.ind_current_dm_index` i ON p.entity_id=i.id WHERE p.close>0 QUALIFY ROW_NUMBER() OVER(PARTITION BY i.code,p.trading_date ORDER BY IF(UPPER(p.source)='NSE',0,1),p.retrieved DESC,p.source)=1''')[0]
    ind=pd.DataFrame([tuple(r) for r in rows],columns=['ticker','label','category','date','price'])
    registry=[('Global',r['category'],r['ticker'],r['label']) for r in exposures() if r['category']!='benchmark']
    registry += [('USA',c,t,t) for c,ts in [('asset',ASSETS),('sector',SECTORS),('factor',FACTORS)] for t in ts if t not in ('^VIX','VTI')]
    registry += [('India',str(r.category).lower(),r.ticker,r.label) for r in ind[['ticker','label','category']].drop_duplicates().itertuples() if str(r.category).upper() in ('SECTOR','FACTOR','BENCHMARK') and r.ticker!='NIFTY_500']
    # Domestic INR assets only; exclude non-INR and non-price-index series to avoid mixed return bases.
    rows=store.q(f'''SELECT a.code,a.name,a.asset_class,CAST(p.trading_date AS DATE),p.close FROM `{d}.ind_current_ft_asset_daily_price` p JOIN `{d}.ind_current_dm_asset` a ON p.entity_id=a.code WHERE a.currency='INR' AND a.price_type='PRICE_INDEX' AND p.close>0 QUALIFY ROW_NUMBER() OVER(PARTITION BY a.code,p.trading_date ORDER BY IF(UPPER(p.source)='NSE',0,1),p.retrieved DESC,p.source)=1''')[0]
    assets=pd.DataFrame([tuple(r) for r in rows],columns=ind.columns)
    registry += [('India','asset',r.ticker,r.label) for r in assets[['ticker','label']].drop_duplicates().itertuples() if r.ticker!='NIFTY_500']
    def series(data,t):
        a=data[data.ticker==t]; return pd.Series(a.price.astype(float).values,index=pd.to_datetime(a.date),dtype=float)
    output=[]; coverage=[]
    for scope,cat,t,label in registry:
        data=ind if scope=='India' else us; b=series(data,BENCHMARKS[scope]); p=series(assets if scope=='India' and cat=='asset' else data,t)
        x=calculate(p,b)
        coverage.append(dict(scope=scope,category=cat,ticker=t,observations=len(x),last_date=str(x.index.max().date()) if len(x) else None))
        if x.empty:continue
        x['scope']=scope;x['category']=cat;x['ticker']=t;x['label']=label;x['benchmark']=BENCHMARKS[scope];x['return_basis']='INR price index' if scope=='India' else 'USD adjusted price';x['trend_strength']=x.price/x.ma200-1
        x.index.name='date';output.append(x.reset_index())
    if not output:raise RuntimeError('No aligned rotation data')
    result=score(pd.concat(output,ignore_index=True)); result['date']=result.date.dt.strftime('%Y-%m-%d')
    path=Path('pilot-evidence');path.mkdir(exist_ok=True)
    # Atomic single-file publication; frontend never scans raw financial tables.
    tmp=path/'rotation_v20.tmp';result.to_csv(tmp,index=False,compression='gzip');os.replace(tmp,path/'rotation_v20.csv.gz')
    (path/'rotation_coverage_v20.json').write_text(json.dumps(coverage,indent=2))
    return len(result)
