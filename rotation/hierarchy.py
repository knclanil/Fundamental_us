"""Explicit hierarchy proxies: no averaging, no silent substitution."""
import colorsys
import pandas as pd
from .asset_registry import group
GLOBAL_CLASSES=['Equity','Fixed Income','Commodities','Real Assets','Cash and Cash Equivalents','Currencies','Digital Assets']
CLASS_PROXY={'Global':{'Equity':'VT','Fixed Income':'BNDW','Commodities':'DBC'},'USA':{'Equity':'VTI','Fixed Income':'AGG','Commodities':'DBC','Cash and Cash Equivalents':'BIL'},'India':{'Equity':'NIFTY_TOTAL_MARKET','Cash and Cash Equivalents':'OVERNIGHT_INDEX'}}
SUB_PROXY={'Global':{'Broad Market':'VT','Developed Markets':'URTH','Emerging Markets':'VWO','Broad Bond Market':'BNDW','Broad Commodities':'DBC','Real Estate':'REET','Infrastructure':'IGF','High Yield':'GHYG'},'USA':{'Broad Market':'VTI','Mega Cap':'MGC','Large Cap':'SPY','Mid Cap':'IJH','Small Cap':'IJR','Micro Cap':'IWC','Broad Bond Market':'AGG','Government Bonds':'GOVT','Broad Commodities':'DBC','Real Estate':'VNQ','Infrastructure':'IFRA','Treasury Bills':'BIL'},'India':{'Broad Market':'NIFTY_TOTAL_MARKET','Mid Cap':'NIFTY_MIDCAP_150','Small Cap':'NIFTY_SMALLCAP_250','Micro Cap':'NIFTY_MICROCAP_250','Real Estate':'NIFTY_REITS_INVITS','Money Market':'OVERNIGHT_INDEX'}}
GLOBAL_SUBS={'Fixed Income':['Government Bonds','Corporate Bonds','Inflation-Linked Bonds'],'Commodities':['Industrial Metals','Energy','Agriculture'],'Cash and Cash Equivalents':['Money Market','Short-Term Debt'],'Currencies':['Developed Market Currencies','Emerging Market Currencies']}
def classes(scope,labels):
    return list(dict.fromkeys((GLOBAL_CLASSES if scope=='Global' else [])+sorted({group(scope,t)[0] for t in labels})))
def subcategories(scope,labels,cls):
    return sorted({group(scope,t)[1] for t in labels if group(scope,t)[0]==cls}|set(GLOBAL_SUBS.get(cls,[]) if scope=='Global' else []))
def exposures_level(scope, labels, p, cls=None):
    names={t:n for t,n in labels.items() if cls is None or group(scope,t)[0]==cls}
    return names,p.reindex(columns=list(names)),{t:t for t in names}

def level(scope,labels,p,cls=None,sub=None):
    if sub is not None:
        names={t:n for t,n in labels.items() if group(scope,t)==(cls,sub)}
        return names,p.reindex(columns=list(names)),{t:t for t in names}
    nodes=classes(scope,labels) if cls is None else subcategories(scope,labels,cls)
    proxies=CLASS_PROXY[scope] if cls is None else SUB_PROXY[scope]
    mapping={}; names={}; out=pd.DataFrame(index=p.index)
    for node in nodes:
        members=[t for t in labels if group(scope,t)[0]==(node if cls is None else cls) and (cls is None or group(scope,t)[1]==node)]
        t=proxies.get(node)
        if t not in members:t=None
        # Single-member subcategory is explicitly a proxy, not an aggregate.
        if cls is not None and t is None and len(members)==1 and not (scope=='Global' and node=='Government Bonds'):t=members[0]
        k='node:'+node;names[k]=node;mapping[k]=t
        out[k]=p[t] if t in p else float('nan')
    return names,out,mapping
PALETTE={'Leading':'#34D399','Improving':'#60A5FA','Weakening':'#FBBF24','Lagging':'#F87171','Neutral':'#94A3B8','Unavailable':'#64748B'}
def quadrant(rs,rm):
    if pd.isna(rs) or pd.isna(rm):return 'Unavailable'
    if abs(rs-100)<1e-9 or abs(rm-100)<1e-9:return 'Neutral'
    return ('Leading' if rs>100 else 'Improving') if rm>100 else ('Weakening' if rs>100 else 'Lagging')
def unique_colors(ids):
    result={};used=set()
    for i,t in enumerate(sorted(ids)):
        h=(i*.61803398875)%1;s=.58+.12*(i%3);v=.82+.08*(i%2)
        rgb=tuple(round(x*255) for x in colorsys.hsv_to_rgb(h,s,v));c='#%02x%02x%02x'%rgb
        while c in used:rgb=((rgb[0]+1)%256,rgb[1],rgb[2]);c='#%02x%02x%02x'%rgb
        used.add(c);result[t]=c
    return result
