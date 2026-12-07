"""Current membership graph; no fund nodes. Current-member return backcasts are not historical index reconstructions."""
import hashlib
from itertools import combinations
import pandas as pd
import numpy as np
try:
    from .star import clean, norm, fund_ticker, BENCH
except ImportError:
    from star import clean, norm, fund_ticker, BENCH

HORIZONS={'1W':(5,3),'1M':(21,5),'3M':(63,21),'6M':(126,21),'12M':(252,63)}
ORDER=['Leading','Improving','Weakening','Lagging','Benchmark','Unavailable']
FACTORS={'value':'Value','growth':'Growth','momentum':'Momentum','quality':'Quality','lowvolatility':'Low Volatility','minimumvolatility':'Low Volatility','minvol':'Low Volatility','dividend':'Dividend','alpha':'Alpha','highbeta':'High Beta','size':'Size'}

def factor(name):
    key=norm(name)
    sizes={'nifty100largecap':'Large Cap','niftymidcap150midcap':'Mid Cap','niftysmallcap250smallcap':'Small Cap'}
    if key in sizes:return sizes[key]
    hits={v for k,v in FACTORS.items() if k in key}
    return next(iter(hits)) if len(hits)==1 else ''

def domestic(india, usa):
    a=usa.rename(columns={'Ticker':'ticker','Name':'name','Sector':'sector','Asset Class':'asset_class','Location':'location','Exchange':'exchange'}).copy()
    a['source']='Russell 3000 packaged snapshot';a['as_of']='2026-11-24'
    a=a[a.asset_class.eq('Equity') & a.location.eq('United States')]
    b=india.rename(columns={'symbol':'ticker','index_name':'membership_name'}).copy()
    b['location']='India';b['asset_class']='Equity';b['exchange']='NSE';b['source']='NSE membership'
    return pd.concat([a,b],ignore_index=True)

def build(exposures, rows, scope):
    nodes={}; edges=set(); records=[]; members={}; holding_links={}; root=BENCH[scope]
    def node(k,t,label,proxy=''):
        nodes.setdefault(k,dict(scope=scope,node_id=k,node_type=t,display_name=label,proxy=proxy))
        if proxy and not nodes[k]['proxy']:nodes[k]['proxy']=proxy
        return k
    def link(a,b):
        if a!=b:edges.add(tuple(sorted((a,b))))
    node(root,'Benchmark',root,root);node('Global universe','Global','Global universe');link(root,'Global universe')
    registry={str(r.ticker):str(r.category).title() for r in exposures.itertuples()}
    for r in exposures.to_dict('records'):
        t=clean(r.get('ticker'));kind=clean(r.get('category')).title();label=clean(r.get('label')) or t
        if kind not in ('Country','Asset','Sector','Factor'):continue
        if kind=='Factor':
            f=factor(label)
            if f and scope!='India':node('Factor · '+f,'Factor',f,t);link(root,'Factor · '+f)
            continue
        node(t,kind,f'{t} — {label}' if t!=label else t,t);link(root,t)
    # Resolve missing ISIN only when country/ticker identifies exactly one reported ISIN.
    raw=rows.to_dict('records'); lookup={}
    for r in raw:
        key=(clean(r.get('location')),clean(r.get('ticker')).upper());i=clean(r.get('isin'))
        if i and key[1]:lookup.setdefault(key,set()).add(i)
    for r in raw:
        c=clean(r.get('location'));a=clean(r.get('asset_class'));s=clean(r.get('sector'));t=clean(r.get('ticker'));name=clean(r.get('name'));i=clean(r.get('isin'));src=clean(r.get('source')) or 'ETF snapshot'
        if scope!='Global' and c!={'USA':'United States','India':'India'}[scope]:continue
        if not (t or name or i):continue
        hits=lookup.get((c,t.upper()),set());i=i or (next(iter(hits)) if len(hits)==1 and a.lower()=='equity' else '')
        identity=i or '|'.join([c,a,t.upper(),'' if a.lower()=='equity' and t else name, '' if a.lower()=='equity' and t else clean(r.get('exchange'))])
        h='H:'+hashlib.sha256(identity.encode()).hexdigest()[:24];node(h,'Holding',f'{t} — {name}' if t and name else t or name or i)
        nodes[h].update(ticker=t,country=c,isin=i)
        if name and ' — ' not in nodes[h]['display_name']:nodes[h]['display_name']=f'{t} — {name}' if t else name
        related=[h,'Global universe'];ft=fund_ticker(r,registry)
        for kind,label in [('Country',c),('Asset',a),('Sector',(s or clean(r.get('industry'))) if a.lower()=='equity' else '')]:
            if label:related.append(node(kind+' · '+label,kind,label))
        f= factor(r.get('membership_name')) if clean(r.get('category')).upper()=='FACTOR' else factor(r.get('fund_name')) if 'factor' in clean(r.get('category')).lower() else ''
        if f:related.append(node('Factor · '+f,'Factor',f))
        if ft in nodes and nodes[ft]['node_type']!='Factor':related.append(ft)
        # Map classification nodes to an existing price proxy only on explicit label matches.
        for k in related:
            if k.startswith(('Country ·','Sector ·','Asset ·')):
                matches=[v['proxy'] for v in nodes.values() if v['proxy'] and v['node_type']==nodes[k]['node_type'] and norm(v['display_name'].split(' — ')[-1])==norm(nodes[k]['display_name'])]
                if len(set(matches))==1:nodes[k]['proxy']=matches[0]
        for x in set(related)-{h}:members.setdefault(x,set()).add(h)
        holding_links.setdefault(h,set()).update(related)
        records.append(dict(scope=scope,holding_id=h,country=c,asset=a,sector=s,factor=f,source=src,source_name=clean(r.get('membership_name')) or clean(r.get('fund_name')),as_of=clean(r.get('as_of'))))
    for related in holding_links.values():
        for x,y in combinations(related,2):link(x,y)
    for k,v in nodes.items():v['holding_count']=len(members.get(k,()))
    nd=pd.DataFrame(nodes.values());ed=pd.DataFrame([(scope,x,y) for x,y in sorted(edges)],columns=['scope','source_id','target_id']);mem=pd.DataFrame(records)
    return nd,ed,mem,pd.DataFrame([dict(scope=scope,holdings=sum(v['node_type']=='Holding' for v in nodes.values()),nodes=len(nodes),edges=len(edges),membership_rows=len(mem))])

def derived_prices(nodes,edges,prices,benchmark):
    """Equal daily rebalanced current-member backcast; require 80% daily coverage, no gap bridging."""
    p=prices.copy(); ids=set(nodes.node_id); kinds=dict(zip(nodes.node_id,nodes.node_type)); adj={}
    for a,b in edges[['source_id','target_id']].itertuples(index=False,name=None):
        if kinds.get(a)=='Holding':adj.setdefault(b,set()).add(a)
        if kinds.get(b)=='Holding':adj.setdefault(a,set()).add(b)
    for k,hs in adj.items():
        if kinds[k] not in ('Sector','Factor') or k in p:continue
        available=sorted(hs & set(p.columns));
        if not available:continue
        r=p[available].pct_change(fill_method=None);daily=r.mean(axis=1).where(r.count(axis=1)>=.8*len(hs));valid=daily.notna()
        # Only latest contiguous valid segment; never compound across missing dates.
        if not valid.iloc[-1]:continue
        start=np.flatnonzero(~valid.to_numpy());start=int(start[-1]+1) if len(start) else 0
        p[k]=(1+daily.iloc[start:]).cumprod()*100
    return p
