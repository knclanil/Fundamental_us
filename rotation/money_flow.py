"""CMF/RVOL screening; raw OHLCV, no price trend indicators."""
import numpy as np
import pandas as pd

PERIODS={'1D':1,'1W':5,'1M':21,'3M':63,'6M':126,'9M':189,'YTD':None,'1Y':252}

def metrics(frame, as_of):
    end=pd.Timestamp(as_of).normalize()
    f=frame.copy(); f['date']=pd.to_datetime(f.date,errors='coerce')
    f=f.loc[f.date.le(end)].sort_values('date')
    if f.date.duplicated().any(): raise ValueError('Duplicate security sessions')
    for c in ('high','low','close','volume'): f[c]=pd.to_numeric(f[c],errors='coerce')
    h,l,c,v=(f[k] for k in ('high','low','close','volume'))
    valid=np.isfinite(f[['high','low','close','volume']]).all(axis=1)&(l>0)&(h>=c)&(c>=l)&(v>=0)
    m=((2*c-l-h)/(h-l).replace(0,np.nan)).where(h.ne(l),0).where(valid)
    f['flow']=m*v; f['money']=m*c*v; f['vol']=v.where(valid)
    out={'last_date':f.date.max(),'sessions':len(f)}
    def window(n,prev=False):
        z=f.iloc[:-1] if prev else f
        if n is None:
            if z.empty or z.date.min()>=pd.Timestamp(end.year,1,1):return z.iloc[:0]
            return z[z.date.dt.year.eq(end.year)]
        return z.tail(n) if len(z)>=n else z.iloc[:0]
    def calc(z):
        if z.empty or z[['flow','money','vol']].isna().any().any() or z.vol.sum()<=0:return np.nan,np.nan
        return z.flow.sum()/z.vol.sum(),z.money.sum()
    for p,n in PERIODS.items():
        out['CMF_'+p],out['Flow_'+p]=calc(window(n))
        out['Previous_'+p]=calc(window(n,True))[0]
    z=window(50);out['RVOL']=z.vol.tail(20).mean()/z.vol.mean() if len(z)==50 and z.vol.notna().all() and z.vol.mean()>0 else np.nan
    return out

def screen(frame,anchor='1M'):
    f=frame.copy(); a=f['CMF_'+anchor]; prev=f['Previous_'+anchor]; r=f.RVOL
    f['Persistence']=f[['CMF_'+p for p in PERIODS]].gt(.05).sum(axis=1)
    f['Strong Momentum']=(a>=.05)&(r>=1.15)&(f.Persistence>=4)&(f.CMF_1M>f.CMF_3M)
    f['Early Rotation']=(f.Previous_1W<=.05)&(f.CMF_1W>.05)&(f.Previous_1M<=.05)&(f.CMF_1M>.05)&(r>=1.25)&(f.CMF_6M<0)
    f['Buffered Exit']=(prev>=-.05)&(a<-.05)&(r>=1.15)
    f['Status']=np.select([a.isna()|r.isna(),f['Buffered Exit'],f['Early Rotation'],f['Strong Momentum'],a.between(-.05,.05),a<-.05],['Unavailable','Money leaving','Early rotation','Strong momentum','Neutral','Negative flow'],default='Watch')
    f['Volume flag']=np.select([r.isna(),r<1],['Unavailable','Contracting'],default='Not contracting')
    f['Extended flow']=a>.15
    f['Net flow']=f['Flow_'+anchor]
    return f.sort_values(['CMF_'+anchor,'Net flow','ticker'],ascending=[False,False,True],na_position='last')

def summarize(prices, symbols, mode='common'):
    """Common date uses 95% of peak observed coverage in last ten sessions.
    Individual dates are descriptive only, never for group aggregation.
    """
    p=prices[prices.ticker.isin(symbols)].copy()
    p['date']=pd.to_datetime(p.date,errors='coerce').dt.normalize()
    p=p[['ticker','date','high','low','close','volume']].dropna(subset=['date']).drop_duplicates().reset_index(drop=True)
    conflicts=p.duplicated(['ticker','date'],keep=False)
    for c in ('high','low','close','volume'): p[c]=pd.to_numeric(p[c],errors='coerce')
    valid=np.isfinite(p[['high','low','close','volume']]).all(axis=1)&(p.low>0)&(p.high>=p.close)&(p.close>=p.low)&(p.volume>=0)&~conflicts
    # Keep invalid/conflicting sessions as invalid observations, not silently shorter windows.
    p.loc[~valid,['high','low','close','volume']]=np.nan
    p=p.drop_duplicates(['ticker','date'])
    counts=p.loc[valid.reindex(p.index,fill_value=False)].groupby('date').ticker.nunique().sort_index().tail(10)
    latest=p.date.max(); end=latest
    if mode=='common' and not counts.empty:
        end=counts[counts>=.95*counts.max()].index.max()
    rows=[]
    grouped=dict(tuple(p.groupby('ticker')))
    for ticker in sorted(set(symbols)):
        z=grouped.get(ticker,p.iloc[:0]); last=z.date.max()
        anchor=last if mode=='individual' else end
        row=metrics(z,anchor if pd.notna(anchor) else pd.Timestamp.today())
        reason='Current' if last==latest else 'Stale'
        if pd.isna(last): reason='Missing history'
        elif row['last_date']!=anchor: reason='Missing comparison session'
        elif pd.isna(row['CMF_1D']): reason='Invalid OHLCV or zero volume'
        elif pd.isna(row['CMF_1Y']): reason='Partial history / invalid window'
        if pd.isna(anchor) or row['last_date']!=anchor:
            for k in list(row):
                if k.startswith(('CMF_','Flow_','Previous_')) or k=='RVOL': row[k]=np.nan
        rows.append(dict(ticker=ticker,as_of=anchor,latest_observed=latest,latest_security_date=last,data_status=reason,**row))
    return pd.DataFrame(rows)
