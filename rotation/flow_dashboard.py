"""Compact daily sufficient statistics; current membership backcast, not point-in-time."""
import numpy as np
import pandas as pd
from rotation.money_flow import PERIODS, summarize, screen


def mapping(mem, market):
    m=mem.copy(); m=m[m.symbol.notna() & ~m.symbol.astype(str).str.startswith('unmapped:')]
    rows=[]
    for ticker,g in m.groupby('symbol'):
        name=sorted(set(g.name.dropna().astype(str)))[0] if g.name.notna().any() else ticker
        def unique(values):
            return sorted({str(x).strip() for x in values.dropna() if str(x).strip() and str(x).strip().lower() not in {'unknown','unclassified','nan','none','-'}})
        industries=unique(g['industry']) if 'industry' in g else []
        if market=='USA':
            sectors=unique(g.loc[g.relationship.eq('Reported sector classification'),'index_name'].str.replace(' (classification)','',regex=False))
        else:
            # The existing NSE company master industry field contains broad sectors,
            # not granular industries. Never infer economic sectors from index overlap.
            sectors=industries
            industries=[]
        sector=sectors[0] if len(sectors)==1 else ('Conflicting sector classification' if sectors else 'Sector not available')
        industry=industries[0] if len(industries)==1 else ('Conflicting industry classification' if industries else 'Industry not available')
        rows.extend([(ticker,name,'Market',market),(ticker,name,'Sector',sector),(ticker,name,'Industry',industry)])
        index_rows=g.category.str.upper().eq('SECTOR')
        if market=='USA': index_rows &= ~g.relationship.eq('Reported sector classification')
        rows.extend((ticker,name,'Sectoral Index',x) for x in unique(g.loc[index_rows,'index_name']))
        rows.extend((ticker,name,'Factor',x) for x in unique(g.loc[g.category.str.upper().eq('FACTOR'),'index_name']))
    return pd.DataFrame(rows,columns=['ticker','name','level','group']).drop_duplicates()


def daily(bars,symbols):
    f=bars.loc[bars.ticker.isin(symbols),['ticker','date','high','low','close','volume']].copy()
    f['date']=pd.to_datetime(f.date,errors='coerce'); f=f.dropna(subset=['date']).drop_duplicates()
    conflict=f.duplicated(['ticker','date'],keep=False)
    f.loc[conflict,['high','low','close','volume']]=np.nan
    f=f.drop_duplicates(['ticker','date'])
    for k in ['high','low','close','volume']: f[k]=pd.to_numeric(f[k],errors='coerce')
    h,l,c,v=(f[k] for k in ['high','low','close','volume'])
    valid=np.isfinite(f[['high','low','close','volume']]).all(axis=1)&(l>0)&(h>=c)&(c>=l)&(v>=0)
    mult=((2*c-l-h)/(h-l).replace(0,np.nan)).where(h.ne(l),0).where(valid)
    f['money']=mult*c*v; f['turnover']=(c*v).where(valid); f['signed_volume']=mult*v; f['volume']=v.where(valid)
    return f[['ticker','date','money','turnover','signed_volume','volume']].sort_values(['ticker','date'])


def aggregate(latest, members, anchor):
    """Only eligible anchor observations; factor groups overlap by design."""
    f=members.merge(latest,on='ticker',how='left',validate='many_to_one'); rows=[]
    for group,g in f.groupby('group'):
        z=g[g['Flow_'+anchor].notna()]; r={'group':group,'members':len(g),'covered':len(z)}
        r['Net flow']=z['Flow_'+anchor].sum(min_count=1)
        r['Breadth']=z['CMF_'+anchor].gt(.05).mean() if len(z) else np.nan
        r['Momentum']=int(z['Strong Momentum'].eq(True).sum())
        for p in PERIODS:
            q=g[g['Flow_'+p].notna() & g['Turnover_'+p].gt(0)]
            r[p]=q['Flow_'+p].sum()/q['Turnover_'+p].sum() if len(q) else np.nan
        for k in ['Positive','Negative']: r[k]=z[k+'_'+anchor].sum(min_count=1)
        q=z[z.Turnover50.gt(0)&z.Turnover20.notna()]; r['Relative turnover']=q.Turnover20.sum()/q.Turnover50.sum() if len(q) else np.nan
        rows.append(r)
    return pd.DataFrame(rows)


def enrich(latest, stats):
    rows=[]; anchors=latest.set_index('ticker').as_of
    for ticker,g in stats.groupby('ticker',sort=False):
        end=pd.Timestamp(anchors.get(ticker)); g=g[g.date.le(end)].sort_values('date'); row={'ticker':ticker}
        for p,n in PERIODS.items():
            z=g[g.date.dt.year.eq(end.year)] if n is None else g.tail(n)
            row['Turnover_'+p]=z.turnover.sum(min_count=1)
            row['Positive_'+p]=z.money.clip(lower=0).sum(min_count=1)
            row['Negative_'+p]=z.money.clip(upper=0).sum(min_count=1)
        row['Turnover20']=g.turnover.tail(20).mean() if len(g)>=50 and g.turnover.tail(50).notna().all() else np.nan
        row['Turnover50']=g.turnover.tail(50).mean() if len(g)>=50 and g.turnover.tail(50).notna().all() else np.nan
        rows.append(row)
    cols=['ticker','Turnover20','Turnover50']+[k+'_'+p for p in PERIODS for k in ['Turnover','Positive','Negative']]
    return latest.merge(pd.DataFrame(rows,columns=cols),on='ticker',how='left',validate='one_to_one')


def history(stats,members):
    f=stats.merge(members[['ticker','level','group']].drop_duplicates(),on='ticker'); f['positive']=f.money.clip(lower=0); f['negative']=f.money.clip(upper=0)
    return f.groupby(['level','group','date'],as_index=False)[['money','turnover','positive','negative']].sum(min_count=1)
