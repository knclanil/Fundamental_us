"""Return-based relationship metrics; no imputation or pair-specific date anchors."""
import numpy as np
import pandas as pd

WINDOWS={'1M':21,'3M':63,'6M':126,'9M':189,'1Y':252,'2Y':504,'3Y':756,'5Y':1260}
FREQUENCIES={'Daily':252,'Weekly':52,'Monthly':12}

def prices_wide(frame):
    z=frame[['ticker','date','price']].copy()
    z['date']=pd.to_datetime(z.date,errors='coerce').dt.normalize()
    z['price']=pd.to_numeric(z.price,errors='coerce')
    z=z.dropna(subset=['ticker','date']).drop_duplicates()
    z.loc[~np.isfinite(z.price)|(z.price<=0),'price']=np.nan
    z.loc[z.duplicated(['ticker','date'],keep=False),'price']=np.nan
    z=z.drop_duplicates(['ticker','date'])
    return z.pivot(index='date',columns='ticker',values='price').sort_index()

def returns(prices,frequency='Daily',asof=None):
    p=prices.sort_index().loc[:asof] if asof is not None else prices.sort_index()
    p=p.where(np.isfinite(p)&(p>0))
    if frequency!='Daily':
        # Exact shared bucket endpoint; exclude unfinished calendar buckets.
        rule={'Weekly':'W-FRI','Monthly':'M'}[frequency]
        if p.empty:return p
        last=p.index[-1]
        p=p.groupby(pd.Grouper(freq=rule)).apply(lambda x:x.iloc[-1] if len(x) else pd.Series(np.nan,index=p.columns))
        p=p.loc[:last]
    return p.pct_change(fill_method=None).replace([np.inf,-np.inf],np.nan)

def window(r,period,frequency):
    n=round(WINDOWS[period]*FREQUENCIES[frequency]/252)
    return r.tail(n),n

def required(n):return max(20,int(np.ceil(.9*n)))

def matrix(r,n,method='pearson'):
    out=r.corr(method=method,min_periods=required(n))
    valid=r.iloc[-1].notna() if len(r) else pd.Series(False,index=r.columns)
    out.loc[~valid,:]=np.nan;out.loc[:,~valid]=np.nan
    return out

def compare(r,anchor,n,frequency='Daily'):
    """Vectorized one-to-many, pairwise complete samples; beta of target on anchor."""
    x=r[anchor]; y=r.drop(columns=anchor); mask=y.notna().mul(x.notna(),axis=0).astype(bool)
    a=y.where(mask); b=pd.DataFrame(np.broadcast_to(x.to_numpy()[:,None],y.shape),index=y.index,columns=y.columns).where(mask)
    count=mask.sum(); valid=(count>=required(n)) & mask.iloc[-1] if len(r) else count<0
    sx=b.std();sy=a.std(); cov=((a-a.mean())*(b-b.mean())).sum(min_count=1)/(count-1)
    pearson=(cov/(sx*sy)).clip(-1,1); beta=cov/sx.pow(2); alpha=a.mean()-beta*b.mean(); diff=a-b
    residual=a-b.mul(beta)-alpha
    out=pd.DataFrame({'Observations':count,'Coverage (%)':100*count/n,'Pearson':pearson,'Spearman':a.corrwith(b,method='spearman'),'Beta':beta,'Alpha per period (%)':100*alpha,'R squared':pearson.pow(2),'Residual volatility (%)':100*residual.std()*np.sqrt(FREQUENCIES[frequency]),'Tracking error (%)':100*diff.std()*np.sqrt(FREQUENCIES[frequency]),'Return distance (%)':100*np.sqrt(diff.pow(2).mean())})
    metrics=out.columns[2:];out.loc[~valid,metrics]=np.nan
    out['Status']=np.where(~valid,'Insufficient coverage or stale endpoint',np.where(out.Pearson.isna(),'Constant series','Available'))
    return out.replace([np.inf,-np.inf],np.nan)

def rolling(r,a,b,n):
    if n<20:return pd.Series(np.nan,index=r.index)
    z=r[[a,b]]; c=z[a].rolling(n,min_periods=required(n)).corr(z[b]);return c.where(z.notna().all(axis=1)).clip(-1,1)

def stability(c):
    c=c.dropna()
    if len(c)<20:return {'Rolling observations':len(c)}
    return {'Rolling observations':len(c),'Mean correlation':c.mean(),'Median correlation':c.median(),'Correlation volatility':c.std(),'Minimum':c.min(),'Maximum':c.max(),'Positive frequency (%)':100*c.gt(0).mean(),'Negative frequency (%)':100*c.lt(0).mean(),'Sign reversals':int((np.sign(c)*np.sign(c.shift())<0).sum()),'Change first to last':c.iloc[-1]-c.iloc[0]}
