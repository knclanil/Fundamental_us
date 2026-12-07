"""Directional equal-weight membership exposure; never infer fund weights."""
import pandas as pd


def _memberships(links, direction):
    m=links[['ticker','level','group']].dropna().drop_duplicates()
    s=m[m.level.eq('Sector') & ~m.group.str.contains('unclassified|conflicting|not available|ambiguous',case=False)]
    s=s[~s.ticker.duplicated(keep=False)]
    f=m[m.level.eq('Factor')]
    base,other=(s,f) if direction=='sector' else (f,s)
    return base, other


def exposure(links, direction):
    base, other = _memberships(links, direction)
    totals=base.groupby('group').ticker.nunique()
    pairs=base.merge(other,on='ticker',suffixes=('_base','_other'))
    counts=pd.crosstab(pairs.group_base,pairs.group_other).reindex(index=totals.index,columns=sorted(other.group.unique()),fill_value=0)
    if direction=='factor':
        counts['Sector unavailable']=totals-counts.sum(axis=1)
    return counts.div(totals,axis=0)*100, totals, counts


def exposure_companies(links, direction, row, column):
    """Return the unique securities behind a displayed intersection."""
    base, other = _memberships(links, direction)
    tickers = set(base.ticker if row is None else base.loc[base.group.eq(row), 'ticker'])
    if column is None:
        pass
    elif direction == 'factor' and column == 'Sector unavailable':
        tickers -= set(other.ticker)
    else:
        tickers &= set(other.loc[other.group.eq(column), 'ticker'])
    names = links.loc[links.ticker.isin(tickers), ['ticker', 'name']].copy()
    names['name'] = names.name.fillna(names.ticker).astype(str).str.strip()
    names['name'] = names.name.where(names.name.ne(''), names.ticker)
    return names.sort_values(['name', 'ticker']).drop_duplicates('ticker').reset_index(drop=True)
