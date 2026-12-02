"""Normalized terminal adapter. Synthetic observations never enter production mode."""
import numpy as np
import pandas as pd
from itertools import combinations
BENCH={'Global':'MSCI ACWI','USA':'VTI','India':'Nifty 500'}
SECTORS=['Technology','Banking','Industrials','Energy','Health care','Consumer','Utilities','Materials']
FACTORS=['Value','Growth','Momentum','Quality','Low volatility','Size']

def mock(scope):
    rng=np.random.default_rng(42); dates=pd.bdate_range('2021-01-04',periods=1500); n=len(dates)
    nodes={}; prices={}; edges=set(); holdings=[]; caps={}; volumes={}
    common=rng.normal(.0003,.009,n)
    def add(k,kind,ret):
        nodes[k]=kind; prices[k]=100*np.exp(np.cumsum(ret)); return k
    for b in BENCH.values():add(b,'Benchmark',common+rng.normal(0,.003,n))
    for region,count in [('USA',3000),('India',750)]:
        if scope not in ('Global',region):continue
        country=add(region,'Country',common+rng.normal(.0001,.004,n)); asset=add(region+' Equity','Asset',common+rng.normal(0,.003,n))
        sectors=[add(region+' '+s,'Sector',common+rng.normal(0,.006,n)) for s in SECTORS]
        factors=[add(region+' '+f,'Factor',common+rng.normal(0,.005,n)) for f in FACTORS]
        for k in [country,asset]+sectors+factors:edges.add(tuple(sorted((BENCH[region],k))));edges.add(tuple(sorted((BENCH['Global'],k))))
        for i in range(count):
            k=add('SBI (SBIN) · demo' if region=='India' and i==1 else f'{region}-{i+1:04d}','Holding',common+rng.normal(rng.normal(0,.0002),.015,n)); holdings.append(k);caps[k]=float(rng.lognormal(4,1.5));volumes[k]=float(rng.lognormal(0,.4)); related=[country,asset,sectors[i%len(sectors)],*rng.choice(factors,2,replace=False)]
            if region=='India' and i==1:related.append(factors[0])
            edges.update(tuple(sorted(p)) for p in combinations([k]+related,2))
        for a in ['Gold','Silver','Bonds','Cash']: 
            k=add(region+' '+a,'Asset',common*(.1 if a=='Cash' else -.15)+rng.normal(.0001,.003,n));edges.add(tuple(sorted((country,k))));edges.add(tuple(sorted((BENCH[region],k))))
    return pd.DataFrame(prices,index=dates,dtype='float32'),nodes,edges,holdings,caps,volumes

def published(reader,ref,m,scope):
    """Use actual daily snapshot prices. No synthetic holdings or relationships."""
    frames=[];nodes={};edges=set()
    for g in m['groups']:
        if g['scope']!=scope:continue
        base=f"{scope}/{g['category']}"; kind=g['category'].title()
        for path in m['files']:
            if not path.startswith(base+'/daily-'):continue
            z=reader.read(ref,m,path,columns=['date','ticker','price','benchmark','benchmark_price']); z['date']=pd.to_datetime(z.date)
            for t in z.ticker.unique():nodes[t]=kind;edges.add(tuple(sorted((BENCH[scope],t))))
            frames.append(z.pivot_table(index='date',columns='ticker',values='price',aggfunc='last'))
            frames.append(z.groupby('date').benchmark_price.first().rename(BENCH[scope]).to_frame())
    if not frames:raise ValueError('No published daily prices for scope')
    p=pd.concat(frames,axis=0).groupby(level=0).first().sort_index();nodes[BENCH[scope]]='Benchmark'
    return p,nodes,edges,[],{},{}
