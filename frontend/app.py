"""Compact market dashboard; strict registry, independent absolute and relative analytics."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from data import Reader
from rrg_visual import add_trail
from rotation.leadership import returns,PERIODS
from rotation.dashboard_model import universe,BENCH,MULTI,multi_asset,historical,rrg
st.set_page_config(page_title='Market Intelligence',layout='wide')
st.markdown('<style>.block-container{max-width:1900px;padding-top:4.5rem;padding-bottom:1rem} h1,h2,h3{letter-spacing:-.025em} [data-testid="stVerticalBlock"]{gap:.55rem}</style>',unsafe_allow_html=True)
@st.cache_resource
def reader(repo,token,local):return Reader(repo,token,local)
def secret(k,d):
    try:return st.secrets.get(k,d)
    except (FileNotFoundError,KeyError):return d
scope=st.radio('Market',['Global','USA','India','Wiki'],horizontal=True,key='market_navigation')
with st.sidebar:
    st.header('Market navigation')
    for market in ['Global','USA','India','Wiki']:
        st.button(market, key='nav_'+market, use_container_width=True, disabled=scope==market, on_click=lambda m=market: st.session_state.update(market_navigation=m))
if scope=='Wiki':
    st.title('Analytical Wiki')
    st.markdown('''**Market Leadership and Return Quilt:** independent absolute cumulative returns, calendar windows, no top-N limits. Missing data is N/A. Three- and five-year returns are cumulative.\n\n**Historical comparison:** relative = 100 × (exposure / initial exposure) / (benchmark / initial benchmark); excess = cumulative exposure return minus benchmark return in percentage points. Each pair starts at its first common observation in the selected range. Absolute mode shows both rebased series.\n\n**Relative Rotation Graph — custom methodology (not JdK):** RS = 100 × relative price / relative price N observations ago; RM = 100 × RS / RS M observations ago. Weekly 12/4, daily 63/21, monthly 3/1. Four quadrants split at 100. Trails show chronological movement; arrows point toward the latest distinct observation. Highlighted exposures retain full opacity while others are dimmed.\n\n**Asset benchmark:** proposed transparent 60% equity / 40% government or aggregate bond buy-and-hold reference, initialized at first common observation, no rebalancing. Not an official index. Global VT/BNDW; USA VTI/IEF; India Nifty Total Market/10-year government bond index. No fallback to equity if unavailable. Equity benchmarks use published ACWI, VTI or Nifty 500 price series.\n\n**Coverage:** strict market/category registry excludes unknown instruments and misplaced indices. Global factor proxies excluding USA are explicitly labeled; not comparable to full-world factors without geographic caveats. Official benchmark identities and live price quality require independent verification. USD for Global/USA, INR for India; mixed price and adjusted returns, currency hedging and commodity futures affect comparisons.''')
    for market in BENCH:
        st.subheader(market)
        st.dataframe(pd.DataFrame([{'Category':c,'Exposure':n,'Source identifier':t} for c in (['country','asset','sector','factor'] if market=='Global' else ['asset','sector','factor']) for t,n in universe(market,c).items()]),hide_index=True)
    st.stop()
st.title(scope+' Market Leadership')
cat=st.radio('Rotation',['country','asset','sector','factor'] if scope=='Global' else ['asset','sector','factor'],format_func=lambda x:x.title()+' Rotation',horizontal=True,key=scope+'rotation',label_visibility='collapsed')
key=scope+':'+cat+':'
try:
    r=reader(secret('DASHBOARD_REPO','knclanil/Fundamental_us'),secret('DASHBOARD_TOKEN',''),os.getenv('DASHBOARD_LOCAL',''));ref,m=r.manifest()
    paths=sorted(k for k in m['files'] if k.startswith(f'{scope}/{cat}/daily-'))
    if not paths:st.warning('No published history for this category. Republish warehouse data.');st.stop()
    d=pd.concat([r.read(ref,m,k) for k in paths],ignore_index=True)
except Exception as e:st.error(str(e));st.stop()
labels=universe(scope,cat);d['date']=pd.to_datetime(d.date,errors='coerce');d['price']=pd.to_numeric(d.price,errors='coerce');d=d.dropna(subset=['date','ticker']);raw=d.pivot_table(index='date',columns='ticker',values='price',aggfunc='last').sort_index();p=raw.reindex(columns=list(labels));p=p.where(p>0)
if p.dropna(how='all').empty:st.warning('No mapped exposures have usable prices. Republish or check source coverage.');st.stop()
end=p.dropna(how='all').index.max();first=p.dropna(how='all').index.min()
st.caption(f'As of {end.date()} · {"INR" if scope=="India" else "USD"} · {len(set(raw.columns)-set(labels))} out-of-registry identifiers excluded · Mixed return bases')
if r.warning:st.warning(r.warning)
if not m.get('independent_prices'):st.warning('Legacy snapshot: republish independent prices.')
a,b,c,e=st.columns([1,1,1.4,1.4]);period=a.selectbox('Ranking period',list(PERIODS),index=6,key=key+'period');ascending=b.toggle('Lowest first',key=key+'sort');start=c.date_input('History start',max(first,end-pd.DateOffset(years=1)).date(),min_value=first.date(),max_value=end.date(),key=key+'start');finish=e.date_input('History end',end.date(),min_value=first.date(),max_value=end.date(),key=key+'end')
if start>finish:st.warning('Start must precede end.');st.stop()
with st.expander('Exposure selection',expanded=False):
    chosen=st.multiselect('Search and select exposures',list(labels),default=list(labels),format_func=labels.get,key=key+'selection')
if not chosen:st.info('Select at least one exposure.');st.stop()
end=pd.Timestamp(finish);start=pd.Timestamp(start);q=returns(p,end).loc[chosen].sort_values(period,ascending=ascending,na_position='last');st.caption(f'{q[period].notna().sum()} / {len(chosen)} selected exposures have returns')
benchmark_id,benchmark_name=BENCH[scope]
benchmark=pd.Series(dtype=float)
if 'benchmark_price' in d:benchmark=d.assign(benchmark_price=pd.to_numeric(d.benchmark_price,errors='coerce')).groupby('date').benchmark_price.first().dropna()
if benchmark_id in raw:benchmark=raw[benchmark_id].dropna().combine_first(benchmark)
options=['60/40 Multi-Asset Reference',benchmark_name] if cat=='asset' else [benchmark_name]
choice=st.selectbox('Comparison benchmark (shared by both relative charts)',options,key=key+'bench')
if choice==options[0] and cat=='asset':benchmark=multi_asset(raw,scope);benchmark_name=choice
freqcol,trailcol,modecol=st.columns(3);freq=freqcol.selectbox('RRG frequency',['Weekly','Daily','Monthly'],key=key+'freq');trail=trailcol.selectbox('Trail observations',[4,8,12,26],index=2,key=key+'trail');mode=modecol.selectbox('Historical view',['Relative Performance','Absolute Performance','Excess Return','Historical Rank'],key=key+'mode')
expanded=st.toggle('Expanded charts',key=key+'expand');height=650 if expanded else 350

def show(f,title):
    f.update_layout(title=title,height=height,template='plotly_dark',paper_bgcolor='#142131',plot_bgcolor='#142131',margin=dict(l=10,r=10,t=45,b=30),legend=dict(font=dict(size=10),orientation='h',y=-.15));st.plotly_chart(f,use_container_width=True,key=key+title)
left,right=st.columns([.45,.55]) if not expanded else (st.container(),st.container())
with left:
    with st.container(height=height+30):
        v=q[period].dropna()*100;f=go.Figure(go.Bar(x=v,y=[labels[t] for t in v.index],orientation='h',marker_color=['#65b99d' if x>=0 else '#d18b88' for x in v],text=[f'{x:+.2f}%' for x in v]));f.update_yaxes(autorange='reversed');f.update_layout(height=max(height,len(v)*24+100));f.update_layout(title='Market Leadership by Exposure',template='plotly_dark',paper_bgcolor='#142131',plot_bgcolor='#142131',margin=dict(l=10,r=10,t=45,b=30));st.plotly_chart(f,use_container_width=True,key=key+'bars')
with right:
    st.markdown('**Multi-period Return Quilt (%)**');table=q.rename(index=labels)*100;st.dataframe(table.style.format('{:+.2f}',na_rep='N/A').map(lambda v:'background-color: #245448' if pd.notna(v) and v>0 else 'background-color: #633b40' if pd.notna(v) and v<0 else ''),height=height,use_container_width=True,key=key+'quilt')
left,right=st.columns([.45,.55]) if not expanded else (st.container(),st.container())
with left:
    f=go.Figure();frequency,n,lag={'Weekly':('W-FRI',12,4),'Daily':('Daily',63,21),'Monthly':('ME',3,1)}[freq];missing=[]
    focus=st.multiselect('Highlight exposures in RRG',chosen,format_func=labels.get,key=key+'rrg_focus',help='Selected trails are emphasized; all other exposures remain visible.')
    st.caption('Arrows point toward the latest observation. Larger markers indicate current positions.')
    for t in chosen:
        z=rrg(p[t].loc[:end],benchmark.loc[:end],frequency,n,lag).tail(trail) if not benchmark.empty else pd.DataFrame()
        if z.empty:missing.append(labels[t]);continue
        add_trail(f,z,labels[t],list(labels).index(t),t in focus,bool(focus))
    f.update_xaxes(rangemode='normal');
    f.add_vline(x=100,line_dash='dash');f.add_hline(y=100,line_dash='dash');f.update_xaxes(title='Relative Strength');f.update_yaxes(title='Relative Momentum')
    for x,y,text in [(0,1,'Improving'),(1,1,'Leading'),(0,0,'Lagging'),(1,0,'Weakening')]:f.add_annotation(x=x,y=y,xref='paper',yref='paper',text=text,showarrow=False,xanchor='left' if x==0 else 'right',yanchor='top' if y==1 else 'bottom')
    show(f,'Relative Rotation Graph — Custom')
    if missing:st.caption(f'{len(missing)} exposures lack RRG history.')
with right:
    f=go.Figure()
    if mode=='Historical Rank':
        dates=pd.date_range(start,end,freq='W-FRI');ranks=pd.DataFrame({dt:returns(p,dt)[period].rank(ascending=False,method='min') for dt in dates}).T
        for t in chosen:
            if t in ranks:f.add_scatter(x=ranks.index,y=ranks[t],name=labels[t],mode='lines')
        f.update_yaxes(autorange='reversed')
    elif not benchmark.empty:
        for t in chosen:
            z=historical(p[t],benchmark,start,end,mode)
            if z.empty:continue
            f.add_scatter(x=z.index,y=z[{'Relative Performance':'relative','Absolute Performance':'p','Excess Return':'excess'}[mode]],name=labels[t],mode='lines')
            if mode=='Absolute Performance':f.add_scatter(x=z.index,y=z.b,name=benchmark_name+' vs '+labels[t],mode='lines',line=dict(color='white',dash='dash'),visible='legendonly')
        if mode!='Absolute Performance':f.add_hline(y=100 if mode=='Relative Performance' else 0,line_dash='dash',line_color='white')
        else:
            z=benchmark.loc[start:end].dropna();
            if len(z):f.add_scatter(x=z.index,y=z/z.iloc[0]*100,name=benchmark_name,line=dict(color='white',dash='dash'))
    show(f,'Historical Performance vs. Benchmark' if mode!='Historical Rank' else 'Historical Leadership Rank')
if benchmark.empty:st.warning('Comparison benchmark unavailable. Relative charts require publication of benchmark components; absolute returns remain available.')
with st.expander('Source instruments and coverage'):
    st.dataframe(pd.DataFrame([{'Exposure':n,'Source identifier':t,'Observations':int(p[t].count())} for t,n in labels.items()]),hide_index=True)
