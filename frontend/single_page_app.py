import os
import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from data import Reader
from terminal_data import BENCH,mock,published
from terminal_charts import style,metrics,graph,rotation,correlation,GREEN,RED,BLUE
st.set_page_config(page_title='Global Intelligence Terminal',layout='wide')
st.markdown('<style>.block-container{padding-top:1.5rem} [data-testid="stMetric"]{background:#161B22;border:1px solid #30363D;border-radius:8px;padding:12px} </style>',unsafe_allow_html=True)
st.title('Global Intelligence Terminal')
@st.cache_resource(max_entries=1)
def demo(scope):return mock(scope)
@st.cache_resource(max_entries=1)
def reader(repo,token,local):return Reader(repo,token,local)
def secret(k,d):
    try:return st.secrets.get(k,d)
    except FileNotFoundError:return d
mode=st.sidebar.radio('Data source',['Published','Synthetic demonstration'])
a,b,c=st.columns(3);scope=a.selectbox('Universe',['Global','USA','India'],format_func=lambda x:{'Global':'Global All','USA':'USA 3,000 target','India':'India 750 target'}[x]);window=b.selectbox('Lookback',['1W','1M','3M','YTD','1Y'],index=2);benchmark=c.selectbox('Benchmark',list(BENCH.values()) if mode!='Published' else [BENCH[scope]],index=list(BENCH).index(scope) if mode!='Published' else 0)
m={};r=None
if mode=='Published':
    try:
        r=reader(secret('DASHBOARD_REPO','knclanil/MarketAnalytics'),secret('DASHBOARD_TOKEN',''),os.getenv('DASHBOARD_LOCAL',''));ref,m=r.manifest();p,nodes,edges,holdings,caps,volumes=published(r,ref,m,scope)
    except Exception as e:st.error('Published data unavailable: '+str(e));st.stop()
    st.caption('Published snapshot • '+m['published_at']+' • native return bases; cross-currency comparisons not normalized')
    if r.warning:st.warning(r.warning)
else:
    st.warning('SYNTHETIC DEMONSTRATION — all observations and relationships are simulated, not investment data.');p,nodes,edges,holdings,caps,volumes=demo(scope)
ret,alpha=metrics(p,benchmark,window); ranked=alpha[[k for k in nodes if nodes[k] not in ('Benchmark','Holding')]].dropna().sort_values();keys=ranked.index.tolist();daily=p.pct_change(fill_method=None)
if not keys:st.warning('No eligible exposure returns for this window.');st.stop()
cols=st.columns(4);cols[0].metric(benchmark,f'{ret[benchmark]:+.2%}',f'Ann. vol {daily[benchmark].tail(252).std()*np.sqrt(252):.1%}');cols[1].metric('Leader • '+ranked.index[-1],f'{ranked.iloc[-1]:+.2%}');cols[2].metric('Laggard • '+ranked.index[0],f'{ranked.iloc[0]:+.2%}')
if holdings:
    hp=p[holdings];above=(hp>hp.rolling(200).mean()).mean(axis=1);cols[3].metric('Above 200-DMA',f'{above.iloc[-1]:.1%}',f'{len(holdings):,} holdings')
else:cols[3].metric('Holding breadth','Unavailable')
left,right=st.columns([55,45]); options=['Overview']+sorted(nodes)
with left:
    statekey='node_'+scope+'_'+mode
    def clicked():
        ev=st.session_state.get('network_'+scope+'_'+mode,{}); pts=ev.get('selection',{}).get('points',[])
        if pts and pts[0].get('customdata') in nodes:st.session_state[statekey]=pts[0]['customdata']
    selected=st.selectbox('Find / inspect node',options,key=statekey);selected=None if selected=='Overview' else selected
    event=st.plotly_chart(graph(nodes,edges,alpha,selected),use_container_width=True,on_select=clicked,selection_mode='points',key='network_'+scope+'_'+mode)
    points=event.selection.points
    if points and points[0].get('customdata') in nodes and points[0]['customdata']!=selected:
        st.caption('Clicked: '+points[0]['customdata']+' — choose this node in inspector to expand its neighborhood.')
    if selected:st.write({'node':selected,'tier':nodes[selected],'return':float(ret[selected]),'excess':float(alpha[selected]),'relationships':sum(selected in e for e in edges)})
    st.caption('Progressive disclosure: up to 80 connected holdings. Published mode shows benchmark links only until relational data is published.')
with right:
    tab=st.radio('Analytics',['Rotation & Leadership','Breadth & Sentiment','Macro, FX & Risk'],horizontal=True,label_visibility='collapsed')
    chosen=list(dict.fromkeys(([selected] if selected and selected!=benchmark else [])+keys[-6:]+keys[:4]))
    def show(f):st.plotly_chart(f,use_container_width=True)
    if tab=='Rotation & Leadership':
        show(rotation(p,benchmark,chosen));z=ranked.iloc[np.unique(np.r_[0:min(8,len(ranked)),max(0,len(ranked)-8):len(ranked)])];show(style(go.Figure(go.Bar(x=z*100,y=z.index,orientation='h',marker_color=[GREEN if x>0 else RED for x in z])),'Excess return (%)'))
        quilt=pd.DataFrame({w:metrics(p,benchmark,w)[0][chosen]*100 for w in ['1W','1M','3M','YTD','1Y']});show(style(go.Figure(go.Heatmap(z=quilt.values,x=quilt.columns,y=quilt.index,colorscale='RdYlGn',zmid=0)),'Return quilt (%)'))
    elif tab=='Breadth & Sentiment':
        if holdings:
            f=make_subplots(rows=2,cols=1,shared_xaxes=True);f.add_scatter(x=p.index,y=(hp>hp.rolling(50).mean()).mean(axis=1)*100,name='50 DMA',row=1,col=1);f.add_scatter(x=p.index,y=above*100,name='200 DMA',row=1,col=1);hr=daily[holdings];eq=(1+hr.mean(axis=1).fillna(0)).cumprod();cw=(1+hr.mul(pd.Series(caps)/sum(caps.values())).sum(axis=1)).cumprod();f.add_scatter(x=p.index,y=eq/cw,name='Equal / fixed cap weight',row=2,col=1);show(style(f,'Participation • synthetic fixed weights'))
            z=pd.Series(volumes);sample=ret[holdings].abs().nlargest(150).index;show(style(go.Figure(go.Scatter(x=ret[sample]*100,y=z[sample],text=sample,mode='markers',marker=dict(size=7,color=ret[sample],colorscale='RdYlGn'))),'Relative volume • synthetic, not institutional trades'))
        else:st.info('Holding-level price and volume histories not published.')
        for name in ['flows','volatility','breadth']:
            if name in m.get('intelligence',[]):
                z=r.read(ref,m,'intelligence/'+name+'.parquet');st.subheader(name.title());st.dataframe(z.tail(100),hide_index=True)
        st.caption('PCR deferred. VIX term structure requires compatible published series.')
    else:
        n=30 if st.radio('Correlation window',['30-Day','1-Year'],horizontal=True)=='30-Day' else 252;show(correlation(p,chosen,n))
        x=daily[chosen];bb=daily[benchmark];up=x[bb>0].mean()/bb[bb>0].mean()*100;down=x[bb<0].mean()/bb[bb<0].mean()*100;f=go.Figure(go.Scatter(x=down,y=up,text=chosen,mode='markers+text',textposition='top center'));f.add_vline(x=100);f.add_hline(y=100);f.update_xaxes(title='Downside capture (%)');f.update_yaxes(title='Upside capture (%)');show(style(f,'Daily arithmetic capture'))
        k=selected or benchmark;s=p[k].dropna();dd=s/s.cummax()-1;dr=s.pct_change().dropna();tail=dr[dr<=dr.quantile(.05)];show(style(go.Figure(go.Scatter(x=dd.index,y=dd*100,fill='tozeroy',line_color=RED)),f'{k} drawdown • daily 95% CVaR {tail.mean():.2%}'))
        if 'intermarket' in m.get('intelligence',[]):
            z=r.read(ref,m,'intelligence/intermarket.parquet');z=z[z.scope==scope];f=go.Figure()
            for k,g in z.groupby('pair'):f.add_scatter(x=g.date,y=g.ratio/g.ratio.iloc[0]*100,name=k)
            show(style(f,'Published intermarket ratios • rebased'))
        st.caption('FX comparison unavailable without aligned currency conversion series.')
if m:
    with st.expander('Published data health and supplemental analytics'):
        st.dataframe(pd.DataFrame(m['groups']));st.dataframe(pd.DataFrame(m.get('coverage',[])))
        for name in ['validation','holdings','weighted','regime']:
            if name in m.get('intelligence',[]):
                if st.checkbox('Load '+name):st.dataframe(r.read(ref,m,'intelligence/'+name+'.parquet'),hide_index=True)
