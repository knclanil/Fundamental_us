import os
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
st.set_page_config(page_title='Market Rotation Intelligence',layout='wide')
st.title('Market Rotation Intelligence')
from data import Reader
import time, psutil
@st.cache_resource
def reader(repo,token,local):return Reader(repo,token,local)
def secret(key,default):
    try:return st.secrets.get(key,default)
    except FileNotFoundError:return default
r=reader(os.getenv('DASHBOARD_REPO',secret('DASHBOARD_REPO','knclanil/MarketAnalytics')),secret('DASHBOARD_TOKEN',''),os.getenv('DASHBOARD_LOCAL',''))
try:ref,m=r.manifest()
except RuntimeError as exc:
    st.error('No published dashboard generation available.')
    st.info(str(exc))
    st.caption('Check the global workflow dashboard publication report and dashboard-data branch. No database reset is needed.')
    st.stop()
if r.warning:st.warning(r.warning)
st.caption('Published '+m['published_at']+' | '+m['generation'][:12])
page=st.sidebar.radio('Page',['Market overview','Country rotation','Asset rotation','Sector rotation','Factor rotation','Institutional flows','Volatility','Intermarket','Market regime','Rotation lifecycle','Historical validation','ETF holdings','Weighted fundamentals','Market breadth','Data health'])
extras={'Institutional flows':'flows','Volatility':'volatility','Intermarket':'intermarket','Market regime':'regime','Historical validation':'validation','ETF holdings':'holdings','Weighted fundamentals':'weighted','Market breadth':'breadth'}
if page in extras:
    name=extras[page]
    if name not in m.get('intelligence',[]):st.warning('No published observations for this module.');st.stop()
    z=r.read(ref,m,'intelligence/'+name+'.parquet')
    for col in ('scope','ticker','category','pair','portfolio_id','horizon'):
        if col in z and z[col].nunique()>1:
            choice=st.selectbox(col,['All']+sorted(z[col].dropna().unique().tolist()));z=z if choice=='All' else z[z[col]==choice]
    st.dataframe(z,hide_index=True)
    if name=='validation':st.caption('Retrospective transition events; configured universe, overlapping observations, not point-in-time backtest.')
    st.stop()
if page=='Rotation lifecycle':
    z=r.read(ref,m,'overview.parquet');st.dataframe(z[[c for c in ['scope','category','ticker','date','lifecycle','score'] if c in z]],hide_index=True);st.stop()
if page=='Data health':
    st.dataframe(m['groups']);st.dataframe(m.get('coverage',[]));st.json({'process_rss_MiB':psutil.Process().memory_info().rss/1024**2,'cached_MiB':r.size/1024**2,'cache_hits':r.hits,'cache_misses':r.misses});st.stop()
if page=='Market overview':
    d=r.read(ref,m,'overview.parquet');st.dataframe(d[['scope','category','ticker','date','score','intermediate_quadrant']].sort_values('score',ascending=False),hide_index=True);st.stop()
cat=page.split()[0].lower();groups=[g for g in m['groups'] if g['category']==cat]
scope=st.sidebar.selectbox('Market',['Global'] if cat=='country' else ['Global','USA','India'])
g=next((g for g in groups if g['scope']==scope),None)
if g is None:
    st.warning('No published observations for this market/category. See Data health for exclusions.')
    st.stop()
base=f'{scope}/{cat}'
h=st.sidebar.selectbox('Horizon',['intermediate','tactical','strategic']); trail=st.sidebar.selectbox('Weekly trail',[4,8,12,26],index=2)
day=pd.Timestamp(st.sidebar.date_input('Observation date',pd.Timestamp(g['last']).date(),min_value=pd.Timestamp(g['first']).date(),max_value=pd.Timestamp(g['last']).date()))
if day.date()==pd.Timestamp(g['last']).date():latest=r.read(ref,m,base+'/current.parquet')
else:
    z=pd.concat([r.read(ref,m,k) for k in m['files'] if k.startswith(f'{base}/daily-{day.year}')],ignore_index=True);z=z[z.date<=day]
    if z.empty:st.info('No observations in selected year before date');st.stop()
    latest=z.sort_values('date').groupby('ticker').tail(1).copy()
if base+'/weekly.parquet' in m['files']:a=r.read(ref,m,base+'/weekly.parquet')
else:
    a=pd.concat([r.read(ref,m,k) for k in m['files'] if k.startswith(base+'/daily-')],ignore_index=True).sort_values('date')
    a=a.assign(week=a.date.dt.to_period('W-FRI')).groupby(['ticker','week'],sort=False).tail(1).drop(columns='week')
a=a[a.date<=day]
st.caption(f"Benchmark: {latest.benchmark.iloc[0]} | {', '.join(sorted(latest.return_basis.unique()))} | {latest.date.max().date()} | {len(latest)}/{g['instruments']} instruments")
cols=['ticker','label','date','return_basis','return_1m','return_3m','return_6m','return_1y',h+'_rs',h+'_rm','score','score_change',h+'_quadrant','trend']
if 'asset_class' in latest:cols.insert(2,'asset_class')
if scope=="India" and cat=="asset":st.info("Nifty 500 price-index benchmark. Total-return, spot and futures series have different return bases; comparisons are not like-for-like investment returns.")
if latest.date.nunique()>1:st.warning('Instruments have different last observation dates; stale rows are not current signals.')
st.dataframe(latest[cols].sort_values('score',ascending=False),hide_index=True,use_container_width=True)
st.download_button('Export current ranking',latest.to_csv(index=False),'rotation.csv')
left,right=st.columns(2)
with left:
    fig=go.Figure()
    for t in latest.ticker:
        z=a[a.ticker==t].sort_values('date').set_index('date').resample('W-FRI').last().dropna(subset=[h+'_rs',h+'_rm']).tail(trail)
        fig.add_trace(go.Scatter(x=z[h+'_rs'],y=z[h+'_rm'],mode='lines+markers',name=t,text=z.index.strftime('%Y-%m-%d')))
    fig.add_vline(x=100);fig.add_hline(y=100);fig.update_layout(title='RRG-style rotation trails',xaxis_title='Relative strength',yaxis_title='Relative momentum');st.plotly_chart(fig,use_container_width=True)
with right:
    z=latest.set_index('ticker')[['return_1m','return_3m','return_6m','return_1y']]*100
    st.plotly_chart(px.imshow(z,aspect='auto',color_continuous_scale='RdYlGn',color_continuous_midpoint=0,title='Absolute returns (%)'),use_container_width=True)
z=a.pivot(index='ticker',columns='date',values='rank').T.resample('W-FRI').last().tail(52).T
st.plotly_chart(px.imshow(z,aspect='auto',title='Weekly leadership rank history',color_continuous_scale='RdYlGn_r'),use_container_width=True)
t=st.selectbox('Instrument detail',sorted(latest.ticker.unique()));z=a[a.ticker==t];st.plotly_chart(px.line(z,x='date',y=['price','ma50','ma200'],title=t+' absolute trend'),use_container_width=True);st.plotly_chart(px.line(z,x='date',y='relative_line',title='Relative wealth line'),use_container_width=True)
st.subheader('Recent transitions');st.dataframe(a[a.event.fillna('').ne('')].sort_values('date',ascending=False)[['date','ticker','event']].head(50),hide_index=True)
