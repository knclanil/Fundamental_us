"""Build immutable, independently readable dashboard files from validated rotation output."""
import hashlib,json,os,shutil,tempfile
from pathlib import Path
import pandas as pd

def build(source, destination):
    source=Path(source); destination=Path(destination)
    d=pd.read_csv(source,parse_dates=['date'])
    keys=['scope','category','ticker','date']
    if d.empty or d[keys].isna().any().any() or d.duplicated(keys).any(): raise ValueError('Invalid rotation keys')
    if not {'Global','USA','India'}.issubset(set(d.scope)): raise ValueError('Missing market; retain previous publication')
    for scope,b in [('Global','ACWI'),('USA','VTI'),('India','NIFTY_500')]:
        if set(d.loc[d.scope==scope,'benchmark'])!={b}: raise ValueError('Unexpected benchmark')
    destination.mkdir(parents=True,exist_ok=False)
    files={}; groups=[]; summaries=[]
    def write(name,frame):
        p=destination/name;p.parent.mkdir(parents=True,exist_ok=True)
        frame.to_parquet(p,index=False,compression='zstd')
        files[name]={'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
    for (scope,cat),a in d.groupby(['scope','category']):
        if not str(cat).isalnum(): raise ValueError('Invalid category')
        base=f'{scope}/{cat}';a=a.sort_values('date');latest=a.groupby('ticker',sort=False).tail(1)
        groups.append({'scope':scope,'category':cat,'first':str(a.date.min().date()),'last':str(a.date.max().date()),'instruments':int(a.ticker.nunique()),'current':len(latest)})
        summaries.append(latest)
        write(base+'/current.parquet',latest)
        weekly=a.assign(week=a.date.dt.to_period('W-FRI')).groupby(['ticker','week'],sort=False).tail(1).drop(columns='week')
        write(base+'/weekly.parquet',weekly)
        for year,z in a.groupby(a.date.dt.year):write(f'{base}/daily-{year}.parquet',z)
    write('overview.parquet',pd.concat(summaries,ignore_index=True))
    extras=[]
    for p in sorted(source.parent.glob('v30_*.csv.gz')):
        name=p.name.removeprefix('v30_').removesuffix('.csv.gz')
        write('intelligence/'+name+'.parquet',pd.read_csv(p));extras.append(name)
    from frontend.knowledge import build as build_graph, domestic, derived_prices, HORIZONS
    from frontend.star import BENCH
    from frontend.knowledge import ORDER
    import numpy as np
    def read_kg(name):
        p=source.parent/('kg_'+name+'.csv.gz')
        try:return pd.read_csv(p,dtype={'ticker':str,'symbol':str,'isin':str})
        except (FileNotFoundError,pd.errors.EmptyDataError):return pd.DataFrame()
    hp=source.parent/'v30_star_holdings.csv.gz'
    if not hp.exists():hp=source.parent/'v30_holdings.csv.gz'
    holdings=pd.read_csv(hp,dtype={'portfolio_id':str,'ticker':str}) if hp.exists() else pd.DataFrame()
    india=read_kg('india_membership')
    if not india.empty and 'index_code' in india:
        write('holdings/india-membership.parquet',india)
        hp_ind=read_kg('india_holding_prices')
        if not hp_ind.empty:
            hp_ind['date']=pd.to_datetime(hp_ind.date)
            hp_ind=hp_ind[hp_ind.ticker.isin(india.symbol)]
            for year,part in hp_ind.groupby(hp_ind.date.dt.year):
                write(f'holdings/india-prices-{year}.parquet',part)

    from rotation.international_holdings import memberships
    portfolios=read_kg('usa_portfolios'); us_prices=read_kg('usa_holding_prices')
    for scope in ('USA','Global'):
        mem=memberships(portfolios,scope)
        if mem.empty:continue
        prefix=scope.lower()
        write(f'holdings/{prefix}-membership.parquet',mem)
        if not us_prices.empty:
            q=us_prices[us_prices.ticker.isin(mem.symbol)].copy()
            q['date']=pd.to_datetime(q.date)
            for year,part in q.groupby(q.date.dt.year):write(f'holdings/{prefix}-prices-{year}.parquet',part)

    usa=pd.read_csv(Path(__file__).resolve().parents[1]/'data/IWV_holdings.csv',skiprows=9,dtype=str)
    holdings=pd.concat([holdings,domestic(india,usa)],ignore_index=True)
    stars=[]; rotations=[]
    for scope in ('Global','USA','India'):
        z=d[d.scope.eq(scope)]; nd,ed,mem,cov=build_graph(z[['ticker','category','label']].drop_duplicates() if 'label' in z else z[['ticker','category']].drop_duplicates(),holdings,scope);stars.append((nd,ed,mem,cov))
        b=BENCH[scope]
        p=z.pivot_table(index='date',columns='ticker',values='price',aggfunc='last') if 'price' in z else pd.DataFrame(index=pd.DatetimeIndex(z.date.unique()))
        p[b]=z.groupby('date').benchmark_price.first() if 'benchmark_price' in z else np.nan
        for region,country in [('usa','United States'),('india','India')]:
            if scope!=({'usa':'USA','india':'India'}[region]) and not(scope=='Global' and region=='usa'):continue
            q=read_kg(region+'_holding_prices')
            if q.empty:continue
            q['date']=pd.to_datetime(q.date);h=nd[(nd.node_type=='Holding') & (nd.country==country)]
            h=h[h.ticker.notna() & ~h.ticker.duplicated(keep=False)]
            q=q.merge(h[['ticker','node_id']],on='ticker');p=p.join(q.pivot_table(index='date',columns='node_id',values='price',aggfunc='last'),how='left')
        p=derived_prices(nd,ed,p,b)
        for row in nd.itertuples():
            key=row.node_id if row.node_id in p else row.proxy
            for horizon,(n,m) in HORIZONS.items():
                rs=rm=period_return=np.nan;status='Unavailable'
                if key in p:
                    pair=p[[key,b]].dropna() if key!=b else p[[b,b]].dropna();pair=pair[(pair>0).all(axis=1)]
                    if len(pair)>n+m and pair.index[-1]==p[b].last_valid_index():
                        period_return=pair.iloc[-1,0]/pair.iloc[-1-n,0]-1;rel=pair.iloc[:,0]/pair.iloc[:,1];strength=100*rel/rel.shift(n);rs=strength.iloc[-1];rm=100*rs/strength.iloc[-1-m]
                        if np.isfinite([rs,rm]).all():status=('Leading' if rm>=100 else 'Weakening') if rs>=100 else ('Improving' if rm>=100 else 'Lagging')
                if row.node_id==b:status='Benchmark'
                rotations.append(dict(scope=scope,node_id=row.node_id,horizon=horizon,RS=rs,RM=rm,period_return=period_return,Rotation=status,method='Current-member equal-weight backcast' if key.startswith(('Sector ·','Factor ·')) and key in p else 'Price proxy / holding price' if key in p else 'Unavailable'))
    for i,name in enumerate(('relationship_nodes','relationship_edges','fact_membership','relationship_coverage')):
        write('intelligence/'+name+'.parquet',pd.concat([x[i] for x in stars],ignore_index=True));extras.append(name)
    write('intelligence/kg_rotation.parquet',pd.DataFrame(rotations));extras.append('kg_rotation')
    if sum(v['bytes'] for v in files.values())>100*1024**2:raise ValueError('Snapshot exceeds 100 MiB')
    manifest={'schema':1,'generation':hashlib.sha256(d.to_csv(index=False).encode()).hexdigest(),'published_at':pd.Timestamp.now(tz='UTC').isoformat(),'groups':groups,'files':files}
    coverage=source.parent/'rotation_coverage_v20.json'
    if coverage.exists():
        manifest['coverage']=json.loads(coverage.read_text())
        manifest['generation']=hashlib.sha256((manifest['generation']+json.dumps(manifest['coverage'],sort_keys=True)).encode()).hexdigest()
    manifest['independent_prices']=bool('independent_prices' in d and d.independent_prices.eq(True).all())
    from .completeness import audit
    report=audit(d,manifest.get('coverage',[]))
    for filename, column in [('market_v60.json','usa_provider_result'),('global_market_v11.json','global_provider_result')]:
        evidence=source.parent/filename
        if evidence.exists():
            results=json.loads(evidence.read_text()).get('prices',{})
            report[column]=report.ticker.map({k:str(v) for k,v in results.items()})
    report.to_csv(source.parent/'instrument_completeness.csv',index=False)
    write('coverage/instruments.parquet',report)
    manifest['instrument_audit']='coverage/instruments.parquet'
    if sum(v['bytes'] for v in files.values())>100*1024**2:raise ValueError('Snapshot exceeds 100 MiB')
    manifest['intelligence']=extras
    manifest['generation']=hashlib.sha256(json.dumps(files,sort_keys=True).encode()+manifest['generation'].encode()).hexdigest()
    (destination/'manifest.json').write_text(json.dumps(manifest,indent=2))
    return manifest

if __name__=='__main__':
    import sys
    build(sys.argv[1],sys.argv[2])
