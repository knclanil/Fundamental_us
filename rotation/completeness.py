"""Reconcile expected dashboard exposures against actual warehouse and snapshot prices."""
import pandas as pd
from .dashboard_model import universe, BENCH, rrg, historical
from .leadership import returns


def expected():
    for scope in BENCH:
        for cat in (['country','asset','sector','factor'] if scope=='Global' else ['asset','sector','factor']):
            for ticker,label in universe(scope,cat).items():
                yield scope,cat,ticker,label
    yield 'Global','factor','ISZE','International Size (disabled)'


def audit(frame, warehouse=None):
    warehouse={(x['scope'],x['category'],x['ticker']):x for x in (warehouse or [])}
    d=frame.copy(); d['date']=pd.to_datetime(d.date)
    d['price']=pd.to_numeric(d.get('price',pd.Series(index=d.index,dtype=float)),errors='coerce')
    d=d[d.price.gt(0)&d.price.lt(float('inf'))]
    groups={(s,c):z for (s,c),z in d.groupby(['scope','category'])}
    rows=[]
    for s,c,t,label in expected():
        z=groups.get((s,c),d.iloc[:0]); a=z[z.ticker.eq(t)]
        p=a.set_index('date').price.sort_index(); end=z.date.max()
        assets=groups.get((s,'asset'),d.iloc[:0])
        candidates={'Global':['VT','ACWI'],'USA':['VTI','ITOT','SPY'],'India':['NIFTY_TOTAL_MARKET','NIFTY_500']}[s]
        b=pd.Series(dtype=float); benchmark_id=None
        for candidate in candidates:
            v=z[z.ticker.eq(candidate)].set_index('date').price.combine_first(assets[assets.ticker.eq(candidate)].set_index('date').price).sort_index()
            if candidate==BENCH[s][0] and 'benchmark_price' in z:
                v=v.combine_first(z.groupby('date').benchmark_price.first().dropna())
            if len(v)>1:
                b=v; benchmark_id=candidate; break
        w=warehouse.get((s,c,t),{}); periods=[]; rr=False; hist=False
        if len(p) and pd.notna(end):
            periods=returns(p.to_frame(t),end).loc[t].dropna().index.tolist()
            rr=not rrg(p,b).loc[end-pd.DateOffset(years=1):end].empty
            hist=not historical(p,b,end-pd.DateOffset(years=1),end,'relative').empty
        status='DISABLED' if t=='ISZE' else 'NO_PUBLISHED_PRICE' if p.empty else 'STALE_VS_CATEGORY' if (end-p.index[-1]).days>7 else 'AVAILABLE'
        rows.append(dict(scope=s,category=c,ticker=t,label=label,warehouse_observations=w.get('observations'),warehouse_status=w.get('status','NOT_REPORTED'),published_observations=len(p),first_date=str(p.index[0].date()) if len(p) else None,last_date=str(p.index[-1].date()) if len(p) else None,status=status,benchmark=benchmark_id,quilt_periods=', '.join(periods),leadership_1Y='1Y' in periods,rrg_weekly=rr,historical_relative=hist))
    return pd.DataFrame(rows)
