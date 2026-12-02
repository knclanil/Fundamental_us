"""Scoped exposure drilldown; intersections use actual shared holding IDs."""
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from knowledge_graph_render import network, COLORS
from knowledge import HORIZONS, ORDER
from terminal_charts import style
from pathlib import Path
import json

KINDS=['Country','Asset','Sector','Factor','Holding']
PALETTE=dict(zip(ORDER,['#69B9A0','#83A9D9','#D6B477','#D38E95','#B3A0D8','#8995A5']))

def adjacency(nodes,edges):
    a={k:set() for k in nodes}
    for u,v in edges:
        if u in a and v in a:a[u].add(v);a[v].add(u)
    return a

def intersect_holdings(nodes,adj,selected):
    hs={k for k in nodes if nodes[k]=='Holding'}
    for k in selected:hs &= ({k} if nodes[k]=='Holding' else adj[k])
    return hs

def names(nodes,labels):
    inv=json.loads((Path(__file__).resolve().parents[1]/'global_core/market_inventory.json').read_text())
    lookup={k:v for group in inv.values() for k,v in group.items()}
    return {k:labels.get(k,k) if labels.get(k,k)!=k else lookup.get(k,k) for k in nodes}

def render(st,nodes,edges,labels,rotations,scope,benchmark,period):
    labels=names(nodes,labels);adj=adjacency(nodes,edges)
    st.caption('Select exposures to narrow the same underlying holdings. Rotation compares each exposure with '+benchmark+'; membership links are not correlations.')
    r=rotations[rotations.horizon.eq(period)].drop_duplicates('node_id').set_index('node_id')
    def status(k):return r.loc[k,'Rotation'] if k in r.index else 'Unavailable'
    def sort(k):return (ORDER.index(status(k)) if status(k) in ORDER else 5,labels[k])
    def grid(keys):
        rows=[]
        for k in sorted(keys,key=sort):
            z=r.loc[k] if k in r.index else {}
            rows.append({'Exposure':labels[k],'Type':nodes[k],'Rotation':status(k),'Relative strength':z.get('RS',np.nan),'Relative momentum':z.get('RM',np.nan),'Return (%)':z.get('period_return',np.nan)*100,'Holdings':len(intersect_holdings(nodes,adj,[k])) if nodes[k]!='Holding' else 1})
        return pd.DataFrame(rows)
    cols=st.columns(4)
    for c,q in zip(cols,ORDER[:4]):c.metric(q,sum(status(k)==q for k in nodes if nodes[k] in KINDS[:-1]))
    st.subheader('Market leadership by exposure')
    tabs=st.tabs(KINDS[:-1])
    for t,kind in zip(tabs,KINDS):
        with t:
            ks=[k for k in nodes if nodes[k]==kind];st.caption(f'{len(ks)} mapped exposures; unavailable observations are retained.')
            st.dataframe(grid(ks),hide_index=True,use_container_width=True)
    st.subheader('Relative rotation map')
    f=go.Figure()
    for kind,symbol in zip(KINDS[:-1],['square','circle','triangle-up','diamond']):
        ks=[k for k in nodes if nodes[k]==kind and k in r.index and np.isfinite([r.loc[k,'RS'],r.loc[k,'RM']]).all()]
        f.add_scatter(x=[r.loc[k,'RS'] for k in ks],y=[r.loc[k,'RM'] for k in ks],text=[labels[k] for k in ks],mode='markers',name=kind,marker=dict(symbol=symbol,size=12,color=[PALETTE[status(k)] for k in ks]),hovertemplate='%{text}<br>Strength %{x:.2f}<br>Momentum %{y:.2f}<extra></extra>')
    f.add_vline(x=100,line_dash='dot');f.add_hline(y=100,line_dash='dot');f.update_xaxes(title='Relative strength (100 = neutral)');f.update_yaxes(title='Relative momentum (100 = neutral)');style(f,'Relative strength and momentum');f.update_layout(height=480);st.plotly_chart(f,use_container_width=True)
    st.subheader('Explore connected holdings')
    selected=[]
    for kind,col in zip(KINDS[:-1],st.columns(4)):
        opts=sorted([k for k in nodes if nodes[k]==kind],key=sort)
        k=col.selectbox(kind,[None]+opts,format_func=lambda k:labels[k] if k else 'All',key='drill_'+scope+kind)
        if k:selected.append(k)
    hs=intersect_holdings(nodes,adj,selected);st.metric('Matching unique holdings',len(hs))
    q=st.text_input('Search matching holdings by name or ticker').casefold();hs={k for k in hs if q in labels[k].casefold()}
    related=set(selected)|hs
    for h in hs:related.update(k for k in adj[h] if nodes[k] in KINDS[:-1])
    st.caption('The table includes every matching holding. The network is a bounded visual sample; choose a holding to inspect all its direct links.')
    focus=st.selectbox('Explore one holding',[None]+sorted(hs,key=sort),format_func=lambda k:labels[k] if k else 'All matching holdings',key='focus_'+scope)
    if focus:related={focus}|adj[focus];st.write('**'+labels[focus]+'** — '+status(focus))
    subset={k:nodes[k] for k in related if nodes[k] in KINDS};ee={(u,v) for u,v in edges if u in subset and v in subset}
    if subset:st.plotly_chart(network(subset,ee,r,selected=focus,limit=20,labels=labels),use_container_width=True)
    st.dataframe(grid(hs if not focus else {focus}),hide_index=True,use_container_width=True)
    st.subheader('Rotation across five horizons')
    ks=([focus] if focus else selected) or [k for k in nodes if nodes[k] in KINDS[:-1]]
    matrix=rotations[rotations.node_id.isin(ks)].pivot_table(index='node_id',columns='horizon',values='Rotation',aggfunc='first').reindex(index=sorted(ks,key=sort),columns=list(HORIZONS)).fillna('Unavailable');matrix.index=[labels[k] for k in matrix.index];st.dataframe(matrix, use_container_width=True)
