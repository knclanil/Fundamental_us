"""Append-only state comparison; absence is not a confirmed exit."""
import pandas as pd

def memberships(frame):
    out=[]
    for _,r in frame.iterrows():
        for name,ok in [('High quality',r.quality>=75),('Exceptional businesses',r.quality>=85),('Quantitative moat candidates',str(r.moat).startswith('Quantitative')),('Quality value',r.quality>=75 and r.margin_of_safety>=.2),('Potential value traps',r.classification=='Potential value trap')]:
            if ok:out.append((r.market,str(r.company_id),name))
    return set(out)

def events(previous,current,as_of):
    old,new=memberships(previous),memberships(current);covered={(r.market,str(r.company_id)) for _,r in current.iterrows() if pd.notna(r.quality)}
    return [dict(market=m,company_id=c,watchlist=w,event=kind,as_of=as_of) for kind,items in [('entry',new-old),('review_required',old-new)] for m,c,w in sorted(items) if kind=='entry' or (m,c) in covered]
