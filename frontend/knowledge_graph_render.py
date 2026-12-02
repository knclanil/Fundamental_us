"""Layered, evidence-based network. Membership does not imply correlation."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from itertools import combinations
from terminal_charts import style
from star import HORIZONS
COLORS={'Leading':'#69B9A0','Improving':'#83A9D9','Weakening':'#D6B477','Lagging':'#D38E95','Benchmark':'#B3A0D8','Unavailable':'#8995A5'}
TIERS=['Global','Benchmark','Country','Asset','Sector','Holding','Factor']

def rotation_metrics(p,b,horizon):
    n,m=HORIZONS[horizon]; out={}
    for k in p:
        z=pd.concat([p[k],p[b]],axis=1).dropna(); z=z[(z>0).all(axis=1)]
        rs=rm=np.nan
        if len(z)>n+m and z.index[-1]==p[b].last_valid_index():
            rel=z.iloc[:,0]/z.iloc[:,1]; s=100*rel/rel.shift(n);rs=s.iloc[-1];rm=100*rs/s.iloc[-1-m]
        q='Unavailable' if not np.isfinite([rs,rm]).all() else ('Leading' if rm>=100 else 'Weakening') if rs>=100 else ('Improving' if rm>=100 else 'Lagging')
        out[k]=(rs,rm,'Benchmark' if k==b else q)
    return pd.DataFrame.from_dict(out,orient='index',columns=['RS','RM','Rotation'])

def enrich_memberships(nodes,edges,rows,scope):
    """Use reported equity holdings only; scope-qualified IDs avoid ticker collisions.
    Fund membership links only to an existing matching exposure ticker.
    No fabricated factor scores or holding price series."""
    nodes=dict(nodes);edges=set(edges)
    required={'ticker','location','asset_class','sector','portfolio_id'}
    if not required.issubset(rows.columns):return nodes,edges
    def clean(x):return str(x).strip() if pd.notna(x) else ''
    for r in rows.itertuples(index=False):
        country=clean(r.location); ticker=clean(r.ticker); sector=clean(r.sector)
        if clean(r.asset_class).upper()!='EQUITY' or not country or not ticker or ticker=='-':continue
        if scope!='Global' and country!= {'USA':'United States','India':'India'}[scope]:continue
        ids=[(f'Country · {country}','Country'),(f'{country} · Equity','Asset'),(f'{country} · {ticker}','Holding')]
        if sector and sector!='-':ids.append((f'{country} · {sector}','Sector'))
        fund=clean(r.portfolio_id)
        if fund in nodes and nodes[fund] in ('Factor','Sector','Asset','Benchmark','Country'):ids.append((fund,nodes[fund]))
        elif clean(getattr(r,'category',''))=='global_factor' and fund:
            ids.append((f'Factor fund · {clean(getattr(r,"fund_name",""))} [{fund}]','Factor'))
        for k,t in ids:nodes[k]=t
        edges.update(tuple(sorted(pair)) for pair in combinations(dict(ids),2))
    return nodes,edges

def visible_network(nodes,edges,selected=None,depth=1,offset=0,limit=60):
    active={selected} if selected in nodes else set(); frontier=set(active)
    for _ in range(depth):
        nxt={v for u,v in edges if u in frontier}|{u for u,v in edges if v in frontier};frontier=nxt-active;active|=nxt
    candidates=sorted(k for k in (active if active else nodes) if nodes[k]=='Holding' and k!=selected)
    visible={k for k in nodes if nodes[k]!='Holding'}|set(candidates[offset:offset+limit])|({selected} if selected in nodes else set())
    return visible,active,len(candidates)

def network(nodes,edges,rot,selected=None,depth=1,offset=0,limit=60,layers=TIERS,quadrants=None,labels=None):
    labels=labels or {}
    visible,active,total=visible_network(nodes,edges,selected,depth,offset,limit)
    def q(k):return rot.loc[k,'Rotation'] if k in rot.index else 'Benchmark' if nodes[k]=='Benchmark' else 'Unavailable'
    visible={k for k in visible if nodes[k] in layers and (quadrants is None or q(k) in quadrants or k==selected)}
    pos={};f=go.Figure();symbols=['diamond','diamond','hexagon','square','circle','circle','triangle-up']
    for i,t in enumerate(TIERS):
        ks=sorted((k for k in visible if nodes[k]==t),key=lambda k:(list(COLORS).index(q(k)),labels.get(k,k)))
        for j,k in enumerate(ks):pos[k]=(i,1-(j+.5)/len(ks))
    for bright in (False,True):
        x=[];y=[]
        for u,v in sorted(edges):
            if u in pos and v in pos and (not selected or (u in active and v in active))==bright:
                x.extend([pos[u][0],pos[v][0],None]);y.extend([pos[u][1],pos[v][1],None])
        f.add_scatter(x=x,y=y,mode='lines',line=dict(color='#8B949E',width=1.2 if bright else .6),opacity=.55 if bright else .15,hoverinfo='skip',showlegend=False)
    for t,symbol in zip(TIERS,symbols):
        ks=[k for k in pos if nodes[k]==t]
        if not ks:continue
        f.add_scatter(x=[pos[k][0] for k in ks],y=[pos[k][1] for k in ks],mode='markers+text' if len(ks)<=25 else 'markers',text=[labels.get(k,k) for k in ks],textposition='middle right',customdata=ks,name=t,hovertext=[f'{labels.get(k,k)} · {q(k)}' for k in ks],hovertemplate='%{hovertext}<extra></extra>',marker=dict(symbol=symbol,size=13 if t!='Holding' else 9,color=[COLORS[q(k)] for k in ks],opacity=[1 if not selected or k in active else .15 for k in ks],line=dict(color=['#FBBF24' if k==selected else COLORS[q(k)] for k in ks],width=[3 if k==selected else 0 for k in ks])))
    style(f,'Relationship intelligence');f.update_layout(height=720,clickmode='event+select',xaxis=dict(tickvals=list(range(len(TIERS))),ticktext=TIERS,range=[-.25,len(TIERS)],showgrid=False,zeroline=False),yaxis=dict(visible=False,range=[0,1]),showlegend=False);return f
