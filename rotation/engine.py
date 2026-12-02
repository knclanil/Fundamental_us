"""Transparent, trailing-only rotation model. Returns are fractions, scores 0–100."""
import numpy as np
import pandas as pd
HORIZONS={'tactical':(21,5),'intermediate':(63,21),'strategic':(252,63)}
BENCHMARKS={'Global':'ACWI','USA':'VTI','India':'NIFTY_500'}
PERIODS={'1d':1,'1w':5,'1m':21,'3m':63,'6m':126,'1y':252,'3y':756,'5y':1260}

def calculate(price, benchmark, independent=False):
    x=pd.concat([price.rename('price'),benchmark.rename('benchmark_price')],axis=1,join='outer' if independent else 'inner').sort_index()
    if independent:
        x=x[x.price.notna() & (x.price>0)].copy()
        x.loc[x.benchmark_price<=0,'benchmark_price']=np.nan
    else:
        x=x.dropna()
    if not independent: x=x[(x>0).all(axis=1)].copy()
    if x.index.has_duplicates: raise ValueError('Duplicate dates')
    p=x.price; r=p/x.benchmark_price; x['relative_line']=r
    for label,n in PERIODS.items():
        for prefix,s in [('return',p),('relative',r)]:
            v=s/s.shift(n); x[f'{prefix}_{label}']=v**(252/n)-1 if n>252 else v-1
    for n in (20,50,100,200): x[f'ma{n}']=p.rolling(n).mean()
    x['trend']=np.select([(p>x.ma50)&(p>x.ma200),(p<x.ma50)&(p<x.ma200)],['BULLISH','BEARISH'],default='NEUTRAL')
    x.loc[x.ma200.isna(),'trend']='INSUFFICIENT_HISTORY'
    x['volatility']=p.pct_change().rolling(63).std()*np.sqrt(252)
    x['drawdown']=p/p.rolling(252).max()-1
    x['risk_adjusted']=x.return_3m/x.volatility.replace(0,np.nan)
    x['persistence']=(r.diff()>0).astype(float).rolling(63).mean()
    for h,(n,m) in HORIZONS.items():
        rs=100*r/r.shift(n); rm=100*rs/rs.shift(m)
        x[h+'_rs']=rs; x[h+'_rm']=rm
        q=pd.Series(np.select([rs.isna()|rm.isna(),(abs(rs-100)<.5)|(abs(rm-100)<.5),(rs>=100)&(rm>=100),rs>=100,rm>=100],['INSUFFICIENT_HISTORY','NEUTRAL','LEADING','WEAKENING','IMPROVING'],default='LAGGING'),index=x.index)
        x[h+'_quadrant']=q; x[h+'_duration']=q.groupby(q.ne(q.shift()).cumsum()).cumcount()+1
        dx=rs.diff(5); dy=rm.diff(5); x[h+'_heading']=np.degrees(np.arctan2(dy,dx)); x[h+'_velocity']=np.hypot(dx,dy); x[h+'_acceleration']=x[h+'_velocity'].diff(5)
    return x

def score(frame):
    x=frame.copy(); group=['scope','category','date']; g=x.groupby(group)
    def rank(c): return g[c].rank(pct=True,method='average')*100
    absolute=sum(rank('return_'+p)*w for p,w in [('1m',.2),('3m',.35),('6m',.3),('1y',.15)])
    relative=sum(rank('relative_'+p)*w for p,w in [('1m',.2),('3m',.4),('6m',.25),('1y',.15)])
    x['score']=.2*absolute+.25*relative+.2*rank('intermediate_rm')+.15*rank('trend_strength')+.1*rank('persistence')+.1*rank('risk_adjusted')
    x.loc[g['ticker'].transform('size')<3,'score']=np.nan
    x['rank']=x.groupby(group).score.rank(ascending=False,method='min')
    x=x.sort_values('date'); x['score_change']=x.groupby(['scope','category','ticker']).score.diff(21)
    q=x.intermediate_quadrant; prior=x.groupby(['scope','category','ticker']).intermediate_quadrant.shift()
    x['event']=np.where(prior.notna()&q.ne(prior)&q.ne('INSUFFICIENT_HISTORY'),prior.fillna('')+' → '+q,'')
    return x
