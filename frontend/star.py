"""Current-snapshot exposure constellation. Edges retain membership evidence."""
import hashlib
import re
from itertools import combinations
import pandas as pd

HORIZONS={'Ultra Short-Term':(5,3),'Tactical':(21,5),'Intermediate':(63,21),'Positional':(126,21),'Strategic':(252,63),'Structural':(756,126)}
BENCH={'Global':'MSCI ACWI','USA':'VTI','India':'Nifty 500'}

def clean(x):
    return str(x).strip() if pd.notna(x) and str(x).strip() not in ('','-','nan') else ''

def norm(x):return re.sub(r'[^a-z0-9]','',clean(x).lower())

# Match provider fund names, not positional portfolio IDs. Ambiguous matches are rejected.
ALIASES={'IXN':['global tech','global technology'],'IXG':['global financials'],'IXJ':['global healthcare','global health care'],'IXC':['global energy'],'KXI':['global consumer staples'],'RXI':['global consumer discretionary'],'EXI':['global industrials'],'MXI':['global materials'],'JXI':['global utilities'],'IXP':['global communication services','global telecom'],'IVLU':['international developed value factor','international value factor'],'IMTM':['international developed momentum factor','international momentum factor'],'IQLT':['international developed quality factor','international quality factor'],'ACWV':['msci global min vol','msci global minimum volatility'],'IDV':['international select dividend'],'IWFG':['international growth'],'ACWI':['msci acwi'],'SPY':['core s&p 500'],'INDA':['msci india'],'VTI':['total stock market'],'VT':['total world stock'],'REET':['global reit'],'HYG':['iboxx high yield corporate bond'],'LQD':['iboxx investment grade corporate bond'],'IEF':['7-10 year treasury bond'],'GLD':['gold trust'],'BIL':['1-3 month t-bill']}

def fund_ticker(row, registry):
    explicit=clean(row.get('fund_ticker','')).upper()
    if explicit in registry:return explicit
    name=norm(row.get('fund_name','')); hits=[t for t,aliases in ALIASES.items() if t in registry and any(norm(a) in name for a in aliases)]
    return hits[0] if len(hits)==1 else ''

def build_star(exposures, rows, scope):
    nodes={}; edges=set(); memberships=[]; diagnostics=[]
    root=BENCH[scope]; nodes[root]='Benchmark'; nodes['Global universe']='Global'
    def link(a,b):
        if a!=b:edges.add(tuple(sorted((a,b))))
    link(root,'Global universe')
    registry={str(r.ticker):str(r.category).title() for r in exposures.itertuples() if str(r.category).title() in ('Country','Asset','Sector','Factor')}
    nodes.update(registry)
    for k in registry:link(root,k);link('Global universe',k)
    country_proxies={'SPY':'United States','INDA':'India','EWJ':'Japan','MCHI':'China','EWU':'United Kingdom','EWG':'Germany','EWQ':'France','EWL':'Switzerland','EWC':'Canada','EWA':'Australia','EWY':'South Korea','EWT':'Taiwan','EWZ':'Brazil','EWW':'Mexico','EZA':'South Africa','EIDO':'Indonesia','THD':'Thailand','EWM':'Malaysia','KSA':'Saudi Arabia','UAE':'United Arab Emirates'}
    sector_proxies={'IXN':'Technology','IXG':'Financials','IXJ':'Healthcare','IXC':'Energy','KXI':'Consumer Staples','RXI':'Consumer Discretionary','EXI':'Industrials','MXI':'Materials','JXI':'Utilities','IXP':'Communication Services'}
    for r in rows.to_dict('records'):
        country=clean(r.get('location')); asset=clean(r.get('asset_class')); sector=clean(r.get('sector')); ticker=clean(r.get('ticker')); name=clean(r.get('name')); exchange=clean(r.get('exchange')); pid=clean(r.get('portfolio_id'))
        if scope!='Global' and country!= {'USA':'United States','India':'India'}[scope]:continue
        if not asset or not (ticker or name):continue
        isin=clean(r.get('isin')); identity=isin or '|'.join([country,exchange,asset,ticker,name if asset.upper()!='EQUITY' or not exchange or not ticker else ''])
        hid=f'{ticker or name} · {country or asset} [{hashlib.sha256(identity.encode()).hexdigest()[:16]}]'
        nodes[hid]='Holding'; related=['Global universe',root, hid]
        for label,kind in [(country,'Country'),(asset,'Asset'),(sector if asset.upper()=='EQUITY' else '','Sector')]:
            if label:
                k=f'{kind} · {label}';nodes[k]=kind;related.append(k)
        related.extend(t for t,label in country_proxies.items() if registry.get(t)=='Country' and norm(label)==norm(country))
        if asset.upper()=='EQUITY':
            related.extend(t for t,label in sector_proxies.items() if registry.get(t)=='Sector' and norm(label)==norm(sector))
        ft=fund_ticker(r,registry)
        if ft:related.append(ft)
        elif pid:
            category=clean(r.get('category')).lower(); kind='Factor' if 'factor' in category else 'Sector' if 'sector' in category else 'Asset'
            k=f'Fund · {clean(r.get("fund_name")) or pid} [{pid}]';nodes[k]=kind;related.append(k)
        for a,b in combinations(set(related),2):link(a,b)
        memberships.append(dict(scope=scope,holding_id=hid,portfolio_id=pid,fund_ticker=ft,country=country,asset=asset,sector=sector if asset.upper()=='EQUITY' else '',as_of=clean(r.get('as_of')),weight_pct=clean(r.get('weight_pct')),source='reported ETF holdings'))
        diagnostics.append(bool(ft))
    nd=pd.DataFrame([dict(scope=scope,node_id=k,node_type=v) for k,v in sorted(nodes.items())]); ed=pd.DataFrame([dict(scope=scope,source_id=a,target_id=b) for a,b in sorted(edges)],columns=['scope','source_id','target_id']); mem=pd.DataFrame(memberships,columns=['scope','holding_id','portfolio_id','fund_ticker','country','asset','sector','as_of','weight_pct','source'])
    coverage=pd.DataFrame([dict(scope=scope,nodes=len(nodes),edges=len(edges),holdings=sum(v=='Holding' for v in nodes.values()),membership_rows=len(mem),matched_fund_rows=sum(diagnostics),unmatched_fund_rows=len(mem)-sum(diagnostics))])
    return nd,ed,mem,coverage
