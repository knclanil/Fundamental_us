"""Covered, equal-weight peer baskets; no claim of official index attribution."""
import numpy as np
import pandas as pd
from rotation.money_flow import PERIODS


def price_returns(prices, end):
    p=prices[['ticker','date','price']].copy()
    p.date=pd.to_datetime(p.date); p.price=pd.to_numeric(p.price,errors='coerce')
    p=p[p.date.le(pd.Timestamp(end))].drop_duplicates()
    p=p[~p.duplicated(['ticker','date'],keep=False)]
    wide=p.pivot(index='date',columns='ticker',values='price').sort_index()
    wide=wide.where(np.isfinite(wide)&wide.gt(0))
    out=pd.DataFrame(index=wide.columns)
    if wide.empty or wide.index[-1]!=pd.Timestamp(end): return out.reindex(columns=list(PERIODS))
    for period,n in PERIODS.items():
        base=wide.loc[wide.index<pd.Timestamp(end).replace(month=1,day=1)].tail(1) if n is None else wide.iloc[-n-1:-n] if len(wide)>n else wide.iloc[:0]
        out[period]=100*(wide.iloc[-1]/base.iloc[0]-1) if len(base) else np.nan
    return out


def attribution(links, returns, flow):
    m=links[['ticker','name','level','group']].drop_duplicates(['ticker','level','group']).copy()
    m=m[~m.group.str.contains('not available|conflicting|unclassified',case=False,regex=True)]
    m=m.merge(returns.add_prefix('Return_'),left_on='ticker',right_index=True,how='left')
    m=m.merge(flow.drop_duplicates('ticker'),on='ticker',how='left')
    keys=['level','group']; grouped=m.groupby(keys)
    for p in PERIODS:
        r=m['Return_'+p]; count=grouped['Return_'+p].transform('count'); mean=grouped['Return_'+p].transform('mean')
        m['Group return_'+p]=mean; m['Contribution_'+p]=r/count.where(count.gt(0)); m['Relative return_'+p]=(r-mean).where(count.gt(1)); m['Price peers_'+p]=count
        f=m.get('Flow_'+p,pd.Series(np.nan,index=m.index)); t=m.get('Turnover_'+p,pd.Series(np.nan,index=m.index)); valid=f.notna()&t.gt(0)
        f=f.where(valid); t=t.where(valid); g=[m[k] for k in keys]
        peer_t=t.groupby(g).transform('sum')-t; peer_f=f.groupby(g).transform('sum')-f
        m['Normalized flow_'+p]=100*f/t; m['Relative flow_'+p]=100*(f/t-peer_f/peer_t.where(peer_t.gt(0)))
        m['Flow peers_'+p]=valid.groupby(g).transform('sum')
    return m
