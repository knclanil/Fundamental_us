import numpy as np
import pandas as pd
WINDOWS={'1D':1,'1W':5,'1M':21,'3M':63,'6M':126,'YTD':None,'1Y':252,'3Y':756,'5Y':1260}
def exposure_ranking(nodes,alpha,category='All'):
    return alpha.reindex([k for k,v in nodes.items() if (v not in ('Benchmark','Holding') if category=='All' else v==category)]).dropna().sort_values()
def breadth(p):
    out={}
    for n in (50,200):
        ma=p.rolling(n).mean();valid=p.notna()&ma.notna();out[f'{n}-DMA']=(p.gt(ma)&valid).sum(axis=1)/valid.sum(axis=1).replace(0,np.nan)
    return pd.DataFrame(out)
def capture(d,b,keys):
    out={}
    for k in keys:
        z=d[[k,b]].dropna();out[k]=[z.loc[z[b]>0,k].mean()/z.loc[z[b]>0,b].mean()*100,z.loc[z[b]<0,k].mean()/z.loc[z[b]<0,b].mean()*100]
    return pd.DataFrame.from_dict(out,orient='index',columns=['up','down'])
def drawdown(s):
    s=s.dropna();r=s.pct_change().dropna();return s/s.cummax()-1,r[r<=r.quantile(.05)].mean()
def latest_regime(d,s):
    if not {'scope','date','regime'}.issubset(d.columns):return 'N/A'
    z=d[d.scope.eq(s)].sort_values('date');return str(z.regime.iloc[-1]) if len(z) else 'N/A'
