"""India holdings network; current membership and historical price comparisons."""
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from rotation.holdings import network
from rotation.hierarchy import PALETTE


def render(reader,ref,manifest):
    st.caption('India holdings • Current observed constituents; historical prices do not reconstruct past membership. Adjusted company prices versus published index price series; dividend basis may differ.')
    path='holdings/india-membership.parquet'
    if path not in manifest['files']:
        st.info('Holdings snapshot not yet published. Run the scheduled acquisition and publication pipeline.');return
    mem=reader.read(ref,manifest,path).dropna(subset=['index_code','isin','symbol'])
    mem=mem[mem.category.str.upper().isin(['SECTOR','FACTOR'])]
    sectors=mem[mem.category.str.upper().eq('SECTOR')].drop_duplicates('index_code').set_index('index_code').index_name.to_dict()
    if not sectors:st.warning('No verified sector memberships.');return
    a,b,c=st.columns(3)
    sector=a.selectbox('Sector',list(sectors),format_func=sectors.get)
    selected=mem[mem.index_code.eq(sector)]
    mem=mem[mem['isin'].isin(selected['isin'])]
    paths=[k for k in manifest['files'] if k.startswith('holdings/india-prices-')]
    if not paths:st.warning('Company price history unavailable.');return
    raw=pd.concat([reader.read(ref,manifest,k) for k in paths]);raw=raw[raw.ticker.isin(mem.symbol)]
    prices=raw.pivot_table(index='date',columns='ticker',values='price',aggfunc='last').sort_index()
    paths=[k for k in manifest['files'] if k.startswith(('India/sector/daily-','India/factor/daily-','India/asset/daily-'))]
    if not paths:st.warning('Index history unavailable.');return
    d=pd.concat([reader.read(ref,manifest,k) for k in paths]);d.date=pd.to_datetime(d.date)
    indices=d.pivot_table(index='date',columns='ticker',values='price',aggfunc='last').sort_index()
    if 'NIFTY_500' not in indices and 'benchmark_price' in d:indices['NIFTY_500']=d.groupby('date').benchmark_price.first()
    options=[x for x in ['NIFTY_TOTAL_MARKET','NIFTY_500'] if x in indices and indices[x].notna().any()]
    if not options:st.warning('Market benchmark unavailable.');return
    benchmark=b.selectbox('Market benchmark',options)
    end=pd.Timestamp(c.date_input('As of',indices.index.max().date(),min_value=indices.index.min().date(),max_value=indices.index.max().date()))
    nodes,edges=network(mem,prices,indices,benchmark,end)
    focus=st.selectbox('Highlight sector-relative rotation',['All','Leading','Improving','Weakening','Lagging','Neutral','Unavailable'])
    target='index:'+sector
    matching={e['company'] for e in edges if e['index']==target and (focus=='All' or e['status']==focus)}
    groups=[[k for k,v in nodes.items() if v['kind']==kind] for kind in ['Sector','Company','Factor']]
    pos={k:(x,1-(i+.5)/len(g)) for x,g in enumerate(groups) for i,k in enumerate(g)}
    fig=go.Figure()
    for e in edges:
        u,v=e['company'],e['index'];x,y=pos[u];xx,yy=pos[v]
        fig.add_trace(go.Scatter(x=[x,xx],y=[y,yy],mode='lines',line=dict(color=PALETTE[e['status']],width=2),opacity=0.75 if u in matching else .12,hoverinfo='skip',showlegend=False))
    for kind,g in zip(['Sector','Company','Factor'],groups):
        fig.add_trace(go.Scatter(x=[pos[k][0] for k in g],y=[pos[k][1] for k in g],mode='markers+text',text=[nodes[k]['name'] for k in g],textposition='middle right',marker=dict(size=12 if kind=='Company' else 20,symbol={'Company':'circle','Sector':'diamond','Factor':'hexagon'}[kind],color=[PALETTE[nodes[k]['status']] for k in g],opacity=[1 if kind!='Company' or k in matching else .2 for k in g]),hovertext=[f"{nodes[k]['name']} | {nodes[k]['status']} vs market" for k in g],hoverinfo='text',name=kind))
    fig.update_layout(height=max(600,min(1600,len(groups[1])*25)),template='plotly_dark',xaxis=dict(visible=False,range=[-.2,2.9]),yaxis=dict(visible=False),margin=dict(l=10,r=10,t=10,b=10),dragmode='pan')
    st.plotly_chart(fig,use_container_width=True)
    st.caption('Node colors: market-relative rotation. Edge colors: company relative to connected index. Weekly 12/4. Gray = unavailable; highlighted companies match selected sector-relative quadrant.')
    if nodes:
        node=st.selectbox('Inspect node',list(nodes),format_func=lambda k:nodes[k]['name'])
        st.write(nodes[node]);st.dataframe(pd.DataFrame([dict(relationship=nodes[e['index']]['name'] if node==e['company'] else nodes[e['company']]['name'],rotation=e['status'],relative_strength=e['rs'],relative_momentum=e['rm'],excess_return_pp=e['excess']) for e in edges if node in (e['company'],e['index'])]),hide_index=True)
    st.caption(f'Coverage: {len(groups[1])} companies; {len(edges)} verified index relationships; {sum(nodes[k]["status"]!="Unavailable" for k in groups[1])} companies with market rotation.')
