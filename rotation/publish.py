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
    from frontend.star import build_star
    hp=source.parent/'v30_star_holdings.csv.gz'
    if not hp.exists():hp=source.parent/'v30_holdings.csv.gz'
    holdings=pd.read_csv(hp,dtype={'portfolio_id':str,'ticker':str}) if hp.exists() else pd.DataFrame()
    stars=[build_star(d[d.scope.eq(scope)][['ticker','category']].drop_duplicates(),holdings,scope) for scope in ('Global','USA','India')]
    for i,name in enumerate(('relationship_nodes','relationship_edges','fact_membership','relationship_coverage')):
        write('intelligence/'+name+'.parquet',pd.concat([x[i] for x in stars],ignore_index=True));extras.append(name)
    if sum(v['bytes'] for v in files.values())>100*1024**2:raise ValueError('Snapshot exceeds 100 MiB')
    manifest={'schema':1,'generation':hashlib.sha256(d.to_csv(index=False).encode()).hexdigest(),'published_at':pd.Timestamp.now(tz='UTC').isoformat(),'groups':groups,'files':files}
    coverage=source.parent/'rotation_coverage_v20.json'
    if coverage.exists():
        manifest['coverage']=json.loads(coverage.read_text())
        manifest['generation']=hashlib.sha256((manifest['generation']+json.dumps(manifest['coverage'],sort_keys=True)).encode()).hexdigest()
    manifest['intelligence']=extras
    manifest['generation']=hashlib.sha256(json.dumps(files,sort_keys=True).encode()+manifest['generation'].encode()).hexdigest()
    (destination/'manifest.json').write_text(json.dumps(manifest,indent=2))
    return manifest

if __name__=='__main__':
    import sys
    build(sys.argv[1],sys.argv[2])
