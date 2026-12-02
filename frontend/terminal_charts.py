import numpy as np
import pandas as pd
import plotly.graph_objects as go
from scipy.cluster.hierarchy import linkage,leaves_list
from scipy.spatial.distance import squareform
GREEN='#10B981';RED='#EF4444';BLUE='#58A6FF'
def style(f,title):
    f.update_layout(template='plotly_dark',paper_bgcolor='#161B22',plot_bgcolor='#161B22',title=title,margin=dict(l=35,r=15,t=45,b=35),height=340,font=dict(size=11),legend=dict(orientation='h'));return f

def metrics(p,b,w):
    from hybrid import WINDOWS
    n=WINDOWS[w]; start=p.index.searchsorted(pd.Timestamp(p.index[-1].year,1,1))-1 if n is None else len(p)-1-n
    if start<0:return pd.Series(np.nan,index=p.columns),pd.Series(np.nan,index=p.columns)
    r=p.iloc[-1]/p.iloc[start]-1;return r,r-r[b]

def graph(nodes,edges,alpha,selected):
    kinds=['Benchmark','Country','Asset','Sector','Holding','Factor']; neighbors={v if u==selected else u for u,v in edges if selected in (u,v)}; visible={k for k,v in nodes.items() if v!='Holding'}|({selected} if selected else set()); visible|=set(sorted(neighbors & {k for k,v in nodes.items() if v=='Holding'})[:80]); visible &= nodes.keys()
    pos={}; symbols=['diamond','hexagon','square','circle','circle','triangle-up']
    for i,kind in enumerate(kinds):
        ks=sorted(k for k in visible if nodes[k]==kind)
        for j,k in enumerate(ks):pos[k]=(i+(j%4)*.14,(j//4+(j%4)*.22)/max(1,(len(ks)+3)//4))
    f=go.Figure(); active=neighbors|{selected}
    for bright in [False,True]:
        x=[];y=[]
        for u,v in edges:
            if u in pos and v in pos and (not selected or selected in (u,v))==bright:
                x.extend([pos[u][0],pos[v][0],None]);y.extend([pos[u][1],pos[v][1],None])
        f.add_scatter(x=x,y=y,mode='lines',line=dict(color='#8B949E',width=.7),opacity=.65 if bright else .15,hoverinfo='skip',showlegend=False)
    for kind,symbol in zip(kinds,symbols):
        ks=[k for k in pos if nodes[k]==kind]
        if not ks:continue
        f.add_scatter(x=[pos[k][0] for k in ks],y=[pos[k][1] for k in ks],mode='markers',name=kind,customdata=ks,text=ks,hovertemplate='%{text}<extra></extra>',marker=dict(symbol=symbol,size=15 if kind!='Holding' else 8,color=[BLUE if kind=='Benchmark' else GREEN if alpha.get(k,0)>0 else RED if alpha.get(k,0)<0 else '#8B949E' for k in ks],opacity=[1 if not selected or k in active else .15 for k in ks]))
    style(f,'Relational exposure network');f.update_layout(height=690,clickmode='event+select',xaxis=dict(visible=False),yaxis=dict(visible=False));return f

def rotation(p,b,keys,horizon="Intermediate"):
    n,m={"Tactical":(21,5),"Intermediate":(63,21),"Strategic":(252,63)}[horizon];rel=p[keys].div(p[b],axis=0);rs=100*rel/rel.shift(n);rm=100*rs/rs.shift(m);f=go.Figure()
    for k in keys:
        x=rs[k].resample('W-FRI').last().tail(6);y=rm[k].reindex(rs.index).resample('W-FRI').last().tail(6);f.add_scatter(x=x,y=y,mode='lines+markers',name=k,marker=dict(size=[4,5,6,7,8,11][-len(x):]))
    f.add_vline(x=100);f.add_hline(y=100);f.update_xaxes(title='RS-Ratio');f.update_yaxes(title='RS-Momentum');return style(f,'Relative rotation • 5-week trail')

def correlation(p,keys,n):
    c=p[keys].pct_change(fill_method=None).tail(n).corr().dropna(how='all').dropna(axis=1,how='all');c=c.dropna(axis=0);c=c.loc[:,c.index]
    if len(c)>1:
        d=np.clip(1-c.values,0,2);np.fill_diagonal(d,0);order=leaves_list(linkage(squareform(d,checks=False),method='average'));c=c.iloc[order,order]
    return style(go.Figure(go.Heatmap(z=c.values,x=c.columns,y=c.index,zmin=-1,zmax=1,colorscale='RdBu')),'Clustered return correlation')
