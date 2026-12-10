"""Current-membership peer leadership, with fixed-window historical rank migration."""
import numpy as np
import pandas as pd
from rotation.attribution import price_returns
from rotation.money_flow import PERIODS


def _select(conditions, choices, default):
    return np.select([pd.Series(c).fillna(False).to_numpy(dtype=bool) for c in conditions], choices, default=default)


def analyze(prices, links, level='Factor', period='1M', coverage_anchor=False):
    members=links.loc[links.level.eq(level), ['ticker','name','group']].drop_duplicates(['ticker','group'])
    members=members[~members.group.str.contains('unclassified|conflicting|not available|ambiguous',case=False,na=False)]
    p=prices[['ticker','date','price']].copy()
    p.price=pd.to_numeric(p.price,errors='coerce').astype('float64')
    p.date=pd.to_datetime(p.date,errors='coerce'); p=p.dropna(subset=['date'])
    dates=pd.DatetimeIndex(sorted(p.date.unique()))
    if not len(dates) or members.empty: return pd.DataFrame(),pd.DataFrame()
    latest = dates[-1]
    if coverage_anchor:
        # Use a common session, never mix individual security end dates.
        eligible=p[p.ticker.isin(members.ticker)].copy()
        eligible.price=pd.to_numeric(eligible.price,errors='coerce')
        eligible=eligible.drop_duplicates()
        eligible=eligible[~eligible.duplicated(['ticker','date'],keep=False)]
        eligible=eligible[np.isfinite(eligible.price)&eligible.price.gt(0)]
        counts=eligible.groupby('date').ticker.nunique().reindex(dates,fill_value=0)
        recent=counts.tail(10)
        adequate=recent[recent.ge(.95*recent.max()) & recent.gt(0)]
        if len(adequate): dates=dates[dates<=adequate.index[-1]]
    def snapshot(end):
        r=price_returns(p,end).add_prefix('Return ')
        z=members.merge(r,left_on='ticker',right_index=True,how='left')
        for horizon in PERIODS:
            k='Return '+horizon; g=z.groupby('group')[k]; n=g.transform('count')
            z['Relative '+horizon]=(z[k]-g.transform('mean')).where(n.ge(2))
        k='Return '+period; g=z.groupby('group')[k]; n=g.transform('count')
        z['Percentile']=100*(g.rank(method='average')-1)/(n-1).where(n.ge(2))
        z['Rank']=g.rank(ascending=False,method='min').where(n.ge(2)); z['Covered peers']=n
        return z
    now=snapshot(dates[-1]); history=[]
    for offset in sorted(set([0,5,21,63,126]+list(range(0,min(len(dates),253),21)))):
        if offset>=len(dates): continue
        end=dates[-1-offset]; z=now if offset==0 else snapshot(end)
        h=z[['ticker','group','Percentile']].copy(); h['Date']=end; history.append(h)
        if offset in (5,21,63,126):
            label={5:'1W',21:'1M',63:'3M',126:'6M'}[offset]
            now=now.merge(z[['ticker','group','Percentile']].rename(columns={'Percentile':'Prior '+label}),on=['ticker','group'],how='left')
            now['Change '+label]=now.Percentile-now['Prior '+label]
    for label in ('1W','1M','3M','6M'):
        for prefix in ('Prior ','Change '):
            if prefix+label not in now: now[prefix+label]=np.nan
    r=now['Relative '+period]; now['Status']=_select([r.gt(1e-9),r.lt(-1e-9),r.notna()],['Leader','Lagger','Neutral'],default='Unavailable')
    old=now['Prior 3M']; change=now['Change 3M']; recent=now['Relative 1M']; long=now['Relative 6M']; valid=old.notna()&recent.notna()&long.notna()&now.Percentile.notna()
    now['Lifecycle']=_select([~valid,(old.ge(70)|long.gt(0))&change.le(-20)&recent.lt(0),old.le(40)&change.ge(20)&recent.gt(0),long.lt(0)&change.ge(10),long.gt(0)&recent.gt(0)&now.Percentile.ge(70),long.lt(0)&recent.lt(0)],['Unavailable','Deteriorating leader','Emerging leader','Recovering','Established leader','Persistent lagger'],default='Mixed / watch')
    now['Analysis date']=dates[-1]
    now['Latest published price date']=latest
    last=p.groupby('ticker').date.max()
    now['Latest security price date']=now.ticker.map(last)
    now['Price availability']=_select([now['Return '+period].notna() & now.Status.ne('Unavailable'),now['Return '+period].notna(),now['Latest security price date'].isna(),now['Latest security price date'].lt(dates[-1])],['Available','Insufficient covered peers','No matched price history','Stale price history'],default='Missing or invalid window endpoints')
    return now,pd.concat(history,ignore_index=True)
