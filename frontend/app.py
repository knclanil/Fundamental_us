"""Hybrid institutional terminal. Only the selected workspace is rendered."""
import os
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from data import Reader
from terminal_data import BENCH,mock,published
from terminal_charts import style,metrics,graph,rotation,correlation,GREEN,RED
from knowledge_graph_render import network, rotation_metrics, enrich_memberships, visible_network, COLORS, TIERS, HORIZONS
from wiki import render_wiki, help_topic
from hybrid import WINDOWS, exposure_ranking, breadth, capture, drawdown, latest_regime

st.set_page_config(page_title='Global Intelligence | 3.5',layout='wide')
st.markdown('''<style>.block-container{padding-top:1.6rem;max-width:1800px} [data-testid="stMetric"]{background:#182536;border:1px solid #344459;border-radius:6px;padding:14px} [data-testid="stSidebar"]{background:#111C2C} h1,h2,h3{letter-spacing:-.025em} </style>''',unsafe_allow_html=True)
@st.cache_resource(max_entries=1)
def demo(scope): return mock(scope)
@st.cache_resource(max_entries=1)
def reader(repo,token,local): return Reader(repo,token,local)
def secret(k,d):
    try:return st.secrets.get(k,d)
    except FileNotFoundError:return d

def show(f):st.plotly_chart(f,use_container_width=True)
def table(d):st.dataframe(d,hide_index=True,use_container_width=True)
def pct(x):return f'{x:+.2%}' if pd.notna(x) else 'N/A'

st.sidebar.title('◈ Intelligence')
page=st.sidebar.radio('Workspace',['Overview','Rotation','Relationships','Fundamentals','Macro & Sentiment','Risk & Validation','Data Health','Wiki & Methodology'])
mode=st.sidebar.radio('Data source',['Published','Synthetic demonstration'])
st.sidebar.caption('Research Terminal · 3.5')
st.title(page)
if page=='Wiki & Methodology':
    render_wiki();st.stop()
a,b,c=st.columns([2,2,2]);scope=a.selectbox('Universe',list(BENCH),key='scope');window=b.selectbox('Lookback',list(WINDOWS),index=3,key='window');benchmark=c.selectbox('Benchmark',[BENCH[scope]],key='benchmark_'+scope)
m={};r=None;ref=None
if mode=='Published':
    try:
        r=reader(secret('DASHBOARD_REPO','knclanil/Fundamental_us'),secret('DASHBOARD_TOKEN',''),os.getenv('DASHBOARD_LOCAL',''));ref,m=r.manifest()
    except Exception as e:st.error(str(e));st.stop()
    st.caption('PUBLISHED • '+m['published_at']+' • native currency / return bases')
    if r.warning:st.warning(r.warning)
else:st.warning('SYNTHETIC DEMONSTRATION — simulated observations, not investment data.')

def extra(name):
    path='intelligence/'+name+'.parquet'
    if r and path in m.get('files',{}):
        try:return r.read(ref,m,path)
        except Exception:st.warning(name+' snapshot could not be read.')
    return pd.DataFrame()

def load(s):return published(r,ref,m,s) if r else demo(s)

if page=='Data Health':
    help_topic(page)
    if m:
        st.subheader('Relationship coverage');table(extra('relationship_coverage'));st.subheader('Publication and coverage');table(pd.DataFrame(m['groups']));table(pd.DataFrame(m.get('coverage',[])));st.json({'generation':m['generation'],'published_at':m['published_at'],'snapshot_MiB':round(sum(x['bytes'] for x in m['files'].values())/1024**2,2),'cache_MiB':round(r.size/1024**2,2),'cache_hits':r.hits,'cache_misses':r.misses});table(pd.DataFrame([{'file':k,'bytes':v['bytes']} for k,v in m['files'].items()]))
    else:st.info('Demo universe: 3,000 US and 750 India synthetic holdings. No live acquisition status.')
    st.stop()
if page=='Fundamentals':
    help_topic(page)
    st.caption('Global financial coverage is restricted to mapped USA and India companies.')
    choice=st.radio('Research',['ETF Holdings','Weighted fundamentals','Company screener','Company research','Industry'],horizontal=True)
    if choice in ['ETF Holdings','Weighted fundamentals']:
        d=extra('holdings' if choice=='ETF Holdings' else 'weighted')
        if d.empty:st.info('No published dataset for this view.')
        else:
            st.caption('Published source scope: global mapped holdings / USA weighted fundamentals; not a complete domestic universe.')
            if choice=='ETF Holdings' and scope!='Global' and 'company_region' in d:d=d[d.company_region.eq(scope)]
            if choice=='Weighted fundamentals' and scope!='USA':st.info('Weighted fundamentals currently published for USA only.')
            else:
                q=st.text_input('Search rows');table(d[d.astype(str).apply(lambda s:s.str.contains(q,case=False,regex=False)).any(axis=1)] if q else d)
    else:st.info('Company-level financial histories, integrated scores and industry marts are not yet published. No synthetic financial statements are substituted.')
    st.stop()
try:p,nodes,edges,holdings,caps,volumes=load(scope)
except Exception as e:st.error('Scope data unavailable: '+str(e));st.stop()
ret,alpha=metrics(p,benchmark,window);ranked=exposure_ranking(nodes,alpha);keys=ranked.index.tolist();daily=p.pct_change(fill_method=None)
if not keys:st.warning('No eligible exposure returns for this window.')
chosen=keys[-6:]+[k for k in keys[:4] if k not in keys[-6:]]
if page in ('Overview','Relationships'):
    labels={};published_rot=pd.DataFrame()
    if r:
        nd,ed=extra('relationship_nodes'),extra('relationship_edges')
        if not nd.empty and not ed.empty and 'display_name' in nd:
            nd=nd[nd.scope.eq(scope)];ed=ed[ed.scope.eq(scope)]
            nodes=dict(zip(nd.node_id,nd.node_type));edges=set(zip(ed.source_id,ed.target_id))
            if 'display_name' in nd:labels=dict(zip(nd.node_id,nd.display_name))
        else:
            from knowledge import build as build_star
            nd,ed,_,_=build_star(pd.DataFrame([{'ticker':k,'category':v} for k,v in nodes.items()]),extra('holdings'),scope)
            nodes=dict(zip(nd.node_id,nd.node_type));edges=set(zip(ed.source_id,ed.target_id))
            labels=dict(zip(nd.node_id,nd.display_name));st.warning('Legacy snapshot: republish to enable domestic memberships and consolidated rotation.')
    else:
        nodes['Global universe']='Global';edges.update(tuple(sorted(('Global universe',k))) for k in nodes if k!='Global universe')
    from research import render
    from knowledge import HORIZONS as PERIODS
    period=st.radio('Rotation horizon',list(PERIODS),index=2,horizontal=True,key='network_horizon')
    published_rot=extra('kg_rotation')
    if not published_rot.empty:published_rot=published_rot[published_rot.scope.eq(scope)]
    else:
        periods=['Ultra Short-Term','Tactical','Intermediate','Positional','Strategic']
        published_rot=pd.concat([rotation_metrics(p,benchmark,h).rename_axis('node_id').reset_index().assign(horizon=k) for k,h in zip(PERIODS,periods)],ignore_index=True)
        if r:st.warning('Legacy rotation snapshot: republish for holding-derived metrics.')
    render(st,nodes,edges,labels,published_rot,scope,benchmark,period)
    st.caption('Memberships reflect available source snapshots. Historical current-member backcasts are not point-in-time reconstructions.')
elif page=='Rotation':
    help_topic(page)
    category=st.radio('Exposure',['All','Country','Asset','Sector','Factor','Holding'],horizontal=True);ranked=exposure_ranking(nodes,alpha,category);keys=ranked.index.tolist();chosen=keys if category=='Country' else list(dict.fromkeys(keys[-6:]+keys[:4]));horizon=st.radio('Model',list(HORIZONS),index=2,horizontal=True)
    if not chosen:st.info('No eligible observations in this category.');st.stop()
    a,b=st.columns([3,2]);
    with a:show(rotation(p,benchmark,chosen,horizon))
    with b:show(style(go.Figure(go.Bar(x=ranked[chosen]*100,y=chosen,orientation='h',marker_color=[GREEN if ranked[k]>0 else RED for k in chosen])),'Excess return (%)'))
    q=pd.DataFrame({w:metrics(p,benchmark,w)[0][chosen]*100 for w in ['1W','1M','3M','6M','1Y']});from research import names; q.index=[names(nodes,{})[k] for k in q.index];f=style(go.Figure(go.Heatmap(z=q.values,x=q.columns,y=q.index,zmid=0,colorscale=[[0,'#A65E70'],[.5,'#263549'],[1,'#4D9D89']],text=q.round(1).fillna('').astype(str).values,texttemplate='%{text}',colorbar=dict(title='%'))),'Return quilt · cumulative return (%)');f.update_layout(height=max(380,32*len(q)+100));show(f)
    table(ranked.sort_values(ascending=False).rename('Excess return').apply(pct).reset_index(names='Instrument'))
    if r:
        d=r.read(ref,m,'overview.parquet');d=d[d.scope.eq(scope)];cols=[x for x in ['ticker','category','date','lifecycle','intermediate_quadrant','intermediate_rs','intermediate_rm'] if x in d];st.subheader('Published lifecycle and rotation');table(d[cols])
elif page=='Macro & Sentiment':
    help_topic(page)
    a,b=st.columns(2)
    with a:
        z=extra('intermarket');z=z[z.scope.eq(scope)] if 'scope' in z else z
        if z.empty:st.info('Intermarket ratios unavailable.')
        else:
            f=go.Figure()
            for k,g in z.sort_values('date').groupby('pair'):f.add_scatter(x=g.date,y=g.ratio/g.ratio.iloc[0]*100,name=k)
            show(style(f,'Intermarket ratios · rebased'))
    with b:
        z=extra('volatility');z=z[z.scope.eq(scope)] if 'scope' in z and scope!='Global' else z
        if z.empty:st.info('Volatility series unavailable.')
        else:
            f=go.Figure()
            for k,g in z.sort_values('date').groupby('ticker'):f.add_scatter(x=g.date,y=g.level,name=k)
            show(style(f,'Volatility levels'));table(z.sort_values('date').groupby('ticker').tail(1))
    a,b=st.columns(2)
    with a:
        z=extra('flows') if scope in ('Global','India') else pd.DataFrame()
        if z.empty:st.info('India institutional flows unavailable for this view.')
        else:
            f=go.Figure()
            for k,g in z.sort_values('trading_date').groupby('category'):f.add_bar(x=g.trading_date,y=g.net,name=k)
            show(style(f,'India institutional net flows · INR crore'))
    with b:
        if holdings:
            z=breadth(p[holdings]);f=go.Figure()
            for k in z:f.add_scatter(x=z.index,y=z[k]*100,name=k)
            show(style(f,'Holding participation (%) · synthetic'))
        else:
            z=extra('breadth') if scope=='USA' else pd.DataFrame();st.caption('Published USA ETF constituent breadth (not full universe).');table(z) if not z.empty else st.info('Holding breadth unavailable.')
    st.caption('FX conversion and volatility term structure are not yet implemented; PCR deferred.')
elif page=='Risk & Validation':
    help_topic(page)
    if not chosen:st.info('No eligible exposure history.');st.stop()
    st.markdown('**How to read this page:** Correlation measures diversification, capture measures participation in rising and falling markets, and drawdown measures loss from a previous peak. Historical validation describes observed outcomes, not forecasts.')
    n=30 if st.radio('Correlation window',['30-Day','1-Year'],horizontal=True)=='30-Day' else 252;a,b=st.columns(2)
    with a:
        show(correlation(p,chosen,n));st.caption('Near +1: move together. Near 0: weak linear relationship. Near −1: move oppositely.')
    with b:
        z=capture(daily,benchmark,chosen);f=go.Figure(go.Scatter(x=z.down,y=z.up,text=z.index,mode='markers+text',textposition='top center'));f.add_vline(x=100);f.add_hline(y=100);f.update_xaxes(title='Downside capture (%)');f.update_yaxes(title='Upside capture (%)');show(style(f,'Daily arithmetic capture'))
    st.caption('Capture: upside above 100 means stronger average gains on benchmark up days; downside below 100 means smaller average losses on benchmark down days.')
    k=st.selectbox('Drawdown instrument',[benchmark]+keys);dd,cvar=drawdown(p[k]);show(style(go.Figure(go.Scatter(x=dd.index,y=dd*100,fill='tozeroy',line_color=RED)),f'{k} · drawdown · daily 95% CVaR {pct(cvar)}'))
    z=extra('validation');z=z[z.scope.eq(scope)] if 'scope' in z else z
    if z.empty:st.info('Historical signal validation unavailable.')
    else:st.caption('Historical configured universe; not point-in-time or survivorship-bias-free.');table(z.groupby(['lifecycle','horizon']).forward_return.agg(['count','median','mean']).reset_index())
