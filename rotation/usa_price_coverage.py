"""Coverage of actual published holdings, not just warehouse instruments."""
import pandas as pd


def coverage(members,bars):
    symbols=members[['symbol','name']].drop_duplicates('symbol').copy() if not members.empty else pd.DataFrame(columns=['symbol','name'])
    p=bars[['ticker','date','price']].copy();p['date']=pd.to_datetime(p.date,errors='coerce');p['price']=pd.to_numeric(p.price,errors='coerce')
    p=p[p.price.gt(0)&p.date.notna()&p.ticker.isin(symbols.symbol)].drop_duplicates()
    p=p[~p.duplicated(['ticker','date'],keep=False)]
    dates=sorted(p.date.unique()); latest=dates[-1] if dates else pd.NaT
    out=symbols.merge(p.groupby('ticker').date.agg(latest_price='max',observations='count'),left_on='symbol',right_index=True,how='left')
    out['latest_published_session']=latest
    out['status']='STALE';out.loc[out.latest_price.eq(latest),'status']='CURRENT';out.loc[out.latest_price.isna(),'status']='NO_MATCHED_PRICE';out.loc[out.symbol.str.startswith('unmapped:'),'status']='UNMAPPED_SECURITY'
    for n in (5,21,63,126,252):
        eligible=set(p.loc[p.date.eq(latest),'ticker']) & set(p.loc[p.date.eq(dates[-n-1]),'ticker']) if len(dates)>n else set()
        out[f'valid_{n}_session_endpoints']=out.symbol.isin(eligible)
    return out
