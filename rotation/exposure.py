"""Directional equal-weight membership exposure; never infer fund weights."""
import pandas as pd


def exposure(links, direction):
    m=links[['ticker','level','group']].dropna().drop_duplicates()
    s=m[m.level.eq('Sector') & ~m.group.str.contains('unclassified|conflicting|not available|ambiguous',case=False)]
    s=s[~s.ticker.duplicated(keep=False)]
    f=m[m.level.eq('Factor')]
    base,other=(s,f) if direction=='sector' else (f,s)
    totals=base.groupby('group').ticker.nunique()
    pairs=base.merge(other,on='ticker',suffixes=('_base','_other'))
    counts=pd.crosstab(pairs.group_base,pairs.group_other).reindex(index=totals.index,columns=sorted(other.group.unique()),fill_value=0)
    if direction=='factor':
        counts['Sector unavailable']=totals-counts.sum(axis=1)
    return counts.div(totals,axis=0)*100, totals, counts
