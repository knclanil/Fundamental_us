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
    registry += [('USA',c,t,t) for c,ts in [('asset',ASSETS),('sector',SECTORS),('factor',FACTORS)] for t in ts if t != '^VIX']
    registry += [('India',str(r.category).lower(),r.ticker,r.label) for r in ind[['ticker','label','category']].drop_duplicates().itertuples() if str(r.category).upper() in ('SECTOR','FACTOR','BENCHMARK') and r.ticker!='NIFTY_500']
    from .india_assets import load,candidates,eligibility,horizon_status
    assets=candidates(load(store),ind)
    from .v30 import ETF,enrich,supplemental
    extra=us[us.ticker.isin(ETF)].copy()
    extra["label"]=extra.ticker;extra["asset_class"]=extra.ticker.map(ETF);extra["currency"]="INR";extra["price_type"]="ETF";extra["index_category"]="";extra["adjusted"]=extra.price;extra["source"]="YAHOO"
    assets=pd.concat([assets,extra[~extra.ticker.isin(assets.loc[assets.adjusted.notna(),'ticker'])]],ignore_index=True)
    metadata={}; exclusions=[]
    for t,z in assets.groupby('ticker'):
        row=z.iloc[0];status,basis=eligibility(row)
        if status!='ELIGIBLE':
            exclusions.append(dict(scope='India',category='asset',ticker=t,status=status,asset_class=row.asset_class,observations=0))
            continue
        metadata[t]=(row.asset_class,basis)
        registry.append(('India','asset',t,row.label))
        if row.price_type in ('ETF','ETF_PRICE'):
            assets.loc[z.index,'price']=z.adjusted
    def series(data,t):
        a=data[(data.ticker==t)&data.date.notna()&data.price.notna()].copy(); a['date']=pd.to_datetime(a.date); a=a.drop_duplicates('date',keep='first'); return pd.Series(a.price.astype(float).values,index=a.date,dtype=float)
    from .completeness import expected
    for s,c,t,label in expected():
        if s=='India' and c in ('sector','factor'):
            registry.append((s,c,t,label))
    from .dashboard_model import INDIA_SIZE_FACTORS
    registry.extend(('India','factor',t,label) for t,label in INDIA_SIZE_FACTORS.items())
    output=[]; coverage=exclusions
    for (scope,cat,t),label in {(s,c,t):l for s,c,t,l in registry}.items():
        data=ind if scope=='India' else us; b=series(data,BENCHMARKS[scope]); p=series(assets if scope=='India' and cat=='asset' else data,t)
        x=calculate(p,b,independent=True)
        asset_class,basis=metadata.get(t,('','INR price index')) if scope=='India' and cat=='asset' else ('','INR price index' if scope=='India' else 'USD adjusted price')
        coverage.append(dict(scope=scope,category=cat,ticker=t,asset_class=asset_class,return_basis=basis,observations=len(x),status='AVAILABLE' if len(x)>=27 else 'INSUFFICIENT_HISTORY' if len(x) else 'NO_PRICE_HISTORY',horizons=horizon_status(len(x)),last_date=str(x.index.max().date()) if len(x) else None))
        if x.empty:continue
        x['scope']=scope;x['category']=cat;x['ticker']=t;x['label']=label;x['benchmark']=BENCHMARKS[scope];x['return_basis']=basis;x['asset_class']=asset_class;x['trend_strength']=x.price/x.ma200-1
        x.index.name='date';output.append(x.reset_index())
    reported={(x['scope'],x['category'],x['ticker']) for x in coverage}
    for s,c,t,label in expected():
        if (s,c,t) not in reported:
            coverage.append(dict(scope=s,category=c,ticker=t,observations=0,status='DISABLED' if t=='ISZE' else 'NOT_IN_ACQUISITION_OUTPUT'))
    if not output:raise RuntimeError('No aligned rotation data')
    result=enrich(score(pd.concat(output,ignore_index=True))); result['independent_prices']=True; result['date']=result.date.dt.strftime('%Y-%m-%d')
    path=Path('pilot-evidence');path.mkdir(exist_ok=True)
    # Atomic single-file publication; frontend never scans raw financial tables.
    tmp=path/'rotation_v20.tmp';result.to_csv(tmp,index=False,compression='gzip');os.replace(tmp,path/'rotation_v20.csv.gz')
    (path/'rotation_coverage_v20.json').write_text(json.dumps(coverage,indent=2))
    try: supplemental(store,result,us,pd.concat([assets,ind[ind.ticker.eq("NIFTY_500")]],ignore_index=True))
    except Exception as exc: (path/"v30_error.json").write_text(json.dumps({"error":str(exc)}))
    return len(result)
