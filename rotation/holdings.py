"""India pilot: verified index membership, pairwise price rotation, no inferred edges."""
import pandas as pd
from rotation.dashboard_model import rrg, aligned
from rotation.hierarchy import quadrant


def metric(p,b,end,n=12,m=4):
    z=aligned(p.loc[:end],b.loc[:end]); out=dict(status='Unavailable',rs=None,rm=None,excess=None)
    if z.empty or z.index[-1]!=b.loc[:end].last_valid_index(): return out
    h=rrg(z.p,z.b,'W-FRI',n,m)
    if h.empty:return out
    a=h.iloc[-1]; weekly=z.resample('W-FRI').last().dropna()
    out.update(status=quadrant(a.rs,a.rm),rs=float(a.rs),rm=float(a.rm),excess=float(100*(weekly.p.iloc[-1]/weekly.p.iloc[-1-n]-weekly.b.iloc[-1]/weekly.b.iloc[-1-n])))
    return out


def network(membership,prices,indices,benchmark,end):
    """Current observed membership only; historical price backcast explicitly labeled."""
    nodes={}; edges=[]
    if membership.empty:return nodes,edges
    b=indices[benchmark]; empty=pd.Series(dtype=float,index=pd.DatetimeIndex([]))
    for r in membership.dropna(subset=['isin','symbol','index_code']).drop_duplicates(['isin','index_code']).itertuples():
        kind=str(r.category).upper()
        if kind not in ('SECTOR','FACTOR'):continue
        c='company:'+r.isin; k='index:'+r.index_code
        p=prices.get(r.symbol,empty); q=indices.get(r.index_code,empty)
        if c not in nodes:nodes[c]=dict(name=r.name,kind='Company',ticker=r.symbol,**metric(p,b,end))
        if k not in nodes:nodes[k]=dict(name=r.index_name,kind=kind.title(),ticker=r.index_code,**metric(q,b,end))
        edges.append(dict(company=c,index=k,**metric(p,q,end)))
    return nodes,edges
