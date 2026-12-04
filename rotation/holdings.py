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
        if kind not in ('SECTOR','FACTOR','COUNTRY'):continue
        c='company:'+r.isin;k='index:'+r.index_code
        proxy=getattr(r,"proxy",r.index_code); proxy=proxy if pd.notna(proxy) else r.index_code
        p=prices.get(r.symbol,empty);q=indices.get(proxy,empty)
        if c not in nodes:nodes[c]=dict(name=r.name,kind='Company',ticker=r.symbol,**calc(p,b))
        if k not in nodes:nodes[k]=dict(name=r.index_name,kind=kind.title(),ticker=proxy,**calc(q,b))
        edges.append(dict(company=c,index=k,relationship=getattr(r,"relationship","Reported index membership"),**calc(p,q)))
    return nodes,edges

PERFORMANCE_PERIODS=('1D','1W','1M','3M','6M','YTD','1Y')

def comparison_returns(p,b,end):
    """Matched trading dates, anchored to the benchmark's last available session."""
    b=b.loc[:end].dropna().sort_index(); z=aligned(p.loc[:end],b)
    result=pd.DataFrame(index=['Holding return (%)','Reference return (%)','Excess return (pp)'],columns=PERFORMANCE_PERIODS,dtype=float)
    if b.empty or z.empty or z.index[-1]!=b.index[-1]:return result
    end=b.index[-1]
    offsets={'1W':pd.DateOffset(weeks=1),'1M':pd.DateOffset(months=1),'3M':pd.DateOffset(months=3),'6M':pd.DateOffset(months=6),'1Y':pd.DateOffset(years=1)}
    for period in PERFORMANCE_PERIODS:
        target=(b.index[-2] if len(b)>1 else None) if period=='1D' else pd.Timestamp(end.year-1,12,31) if period=='YTD' else end-offsets[period]
        if target is None:continue
        prior=b.loc[:target]
        if prior.empty:continue
        base=prior.index[-1]
        if base not in z.index or base>=end or (target-base).days>7:continue
        a,c=100*(z.iloc[-1]/z.loc[base]-1)
        result[period]=[a,c,a-c]
    return result


def multi_comparison(nodes, edges, prices, indices, benchmark, end, selected, include_sectors=True, extra_refs=()):
    """One row per entity/reference pair; never infer membership."""
    empty=pd.Series(dtype=float,index=pd.DatetimeIndex([]))
    rows=[]
    for key in dict.fromkeys(selected):
        n=nodes[key]; company=n['kind']=='Company'
        p=(prices if company else indices).get(n['ticker'],empty)
        refs={benchmark:benchmark.replace('_',' ').title()}
        if company and include_sectors:
            refs.update((nodes[e['index']]['ticker'],nodes[e['index']]['name']) for e in edges if e['company']==key and nodes[e['index']]['kind']=='Sector')
        refs.update((nodes[k]['ticker'],nodes[k]['name']) for k in extra_refs)
        for code,label in refs.items():
            if not company and code==n['ticker']:continue
            t=comparison_returns(p,indices.get(code,empty),end)
            for metric,values in zip(('Return (%)','Reference return (%)','Excess (pp)'),t.to_numpy()):
                rows.append(dict(Entity=n['name'],Type=n['kind'],Reference=label,Metric=metric,**dict(zip(PERFORMANCE_PERIODS,values))))
    return pd.DataFrame(rows,columns=['Entity','Type','Reference','Metric',*PERFORMANCE_PERIODS])


def related_relationships(nodes, edges, node):
    """Keep membership provenance separate from the connected node name."""
    return [dict(x, connected_entity=nodes[x['index'] if node == x['company'] else x['company']]['name'])
            for x in edges if node in (x['company'], x['index'])]
