"""Verified membership graph with independent return and rotation windows."""
import pandas as pd
from rotation.dashboard_model import rrg, aligned
from rotation.hierarchy import quadrant

FREQUENCIES={'Daily':('Daily',63,21),'Weekly':('W-FRI',12,4),'Monthly':('M',3,1)}

def metric(p,b,end,n=12,m=4,start=None,freq='W-FRI'):
    z=aligned(p.loc[:end],b.loc[:end]); out=dict(status='Unavailable',rs=None,rm=None,excess=None,return_pct=None,benchmark_return=None)
    if z.empty or z.index[-1]!=b.loc[:end].last_valid_index(): return out
    h=rrg(z.p,z.b,freq,n,m)
    if not h.empty:
        a=h.iloc[-1];out.update(status=quadrant(a.rs,a.rm),rs=float(a.rs),rm=float(a.rm))
    if start is None:
        w=z if freq=='Daily' else z.resample(freq).last().dropna()
        base=w.iloc[-1-n] if len(w)>n else None
    else:
        prior=z.loc[:start];base=prior.iloc[-1] if len(prior) and (pd.Timestamp(start)-prior.index[-1]).days<=7 else None
    if base is not None:
        a=100*(z.p.iloc[-1]/base.p-1);c=100*(z.b.iloc[-1]/base.b-1)
        out.update(return_pct=float(a),benchmark_return=float(c),excess=float(a-c))
    return out

def network(membership,prices,indices,benchmark,end,start=None,frequency='Weekly'):
    nodes={};edges=[]
    if membership.empty:return nodes,edges
    b=indices[benchmark];empty=pd.Series(dtype=float,index=pd.DatetimeIndex([]));freq,n,m=FREQUENCIES[frequency]
    def calc(p,q):return metric(p,q,end,n,m,start,freq)
    for r in membership.dropna(subset=['isin','symbol','index_code']).drop_duplicates(['isin','index_code']).itertuples():
        kind=str(r.category).upper()
        if kind not in ('SECTOR','FACTOR'):continue
        c='company:'+r.isin;k='index:'+r.index_code
        p=prices.get(r.symbol,empty);q=indices.get(r.index_code,empty)
        if c not in nodes:nodes[c]=dict(name=r.name,kind='Company',ticker=r.symbol,**calc(p,b))
        if k not in nodes:nodes[k]=dict(name=r.index_name,kind=kind.title(),ticker=r.index_code,**calc(q,b))
        edges.append(dict(company=c,index=k,**calc(p,q)))
    return nodes,edges
