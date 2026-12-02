"""Four-page published-data market leadership dashboard."""
import os,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from data import Reader
from exposure_names import name,GLOBAL,USA
from rotation.leadership import returns,PERIODS
st.set_page_config(page_title='Market Intelligence',layout='wide')
st.markdown('<style>.block-container{max-width:1700px;padding-top:2rem} h1,h2,h3{letter-spacing:-.025em}</style>',unsafe_allow_html=True)
@st.cache_resource
def reader(repo,token,local):return Reader(repo,token,local)
def secret(k,d):
    try:return st.secrets.get(k,d)
    except (FileNotFoundError, KeyError):return d
scope=st.radio('Market',['Global','USA','India','Wiki'],horizontal=True,label_visibility='collapsed')
st.title('Market Intelligence' if scope=='Wiki' else scope+' Market Leadership')
if scope=='Wiki':
    st.markdown('''### Methodology
**Market Leadership by Exposure:** absolute cumulative returns, ranked within each category. No benchmark alignment or top-N cutoff in the new calculation. One day uses the previous observation; other windows use the last observation on or before the calendar boundary; month-end dates compare with prior month ends. Year to date starts at the prior year end. Endpoints more than seven calendar days old are unavailable. Three- and five-year returns are cumulative, not annualized.

**Return quilt:** percentage returns with a zero-centered color scale. Missing observations remain N/A. **Historical performance:** each series rebased to 100 at its first available observation in the selected range; differing start dates are disclosed. **Historical leadership:** weekly sampled ranks based on the selected return horizon, with missing ranks omitted. **Consistency:** fraction of available displayed horizons with positive returns; not a probability or independent statistical sample.

**Sources and limitations:** published warehouse snapshot; US-listed adjusted prices in USD, Indian indices generally INR price returns and Indian ETF adjusted prices. Mixed return bases and hedging can affect comparisons. Commodity futures funds are not spot prices. Global factors may represent different geographical universes; labels disclose known differences. Underlying official index names have not been independently verified. Old snapshots may have benchmark-filtered dates; republish before relying on the new calculation.''')
    st.dataframe(pd.DataFrame([{'Category':c,'Exposure':n,'Source ticker':t} for c,g in GLOBAL.items() for t,n in g.items()]),hide_index=True)
    st.stop()
try:
    r=reader(secret('DASHBOARD_REPO','knclanil/Fundamental_us'),secret('DASHBOARD_TOKEN',''),os.getenv('DASHBOARD_LOCAL',''));ref,m=r.manifest()
except Exception as e:st.error(str(e));st.stop()
st.caption('Published '+m['published_at']+' · '+('INR' if scope=='India' else 'USD')+' · Mixed return bases; see Wiki')
if r.warning:st.warning(r.warning)
if not m.get('independent_prices'):st.warning('Legacy snapshot: republish to restore independent instrument trading dates.')
period=st.selectbox('Ranking period',list(PERIODS),index=6)
ascending=st.toggle('Lowest returns first')
for cat in (['country','asset','sector','factor'] if scope=='Global' else ['asset','sector','factor']):
    try:
        st.header(cat.title()+' Rotation');base=f'{scope}/{cat}/';paths=sorted(k for k in m['files'] if k.startswith(base+'daily-'))
        coverage=[x for x in m.get('coverage',[]) if x.get('scope')==scope and x.get('category')==cat]
        if not paths:
            st.warning('No published history for this category. Run the global acquisition and dashboard publication workflow.');continue
        try:d=pd.concat([r.read(ref,m,k) for k in paths],ignore_index=True)
        except Exception as e:st.error(str(e));continue
        d['date']=pd.to_datetime(d.date,errors='coerce');d['price']=pd.to_numeric(d.price,errors='coerce');d=d.dropna(subset=['date','ticker']);p=d.pivot_table(index='date',columns='ticker',values='price',aggfunc='last').sort_index()
        if p.empty:
            st.warning('Published category has no usable price observations.');continue
        labels={t:name(scope,cat,t,g.label.iloc[-1] if 'label' in g else None) for t,g in d.groupby('ticker')}
        for x in coverage:labels.setdefault(x['ticker'],name(scope,cat,x['ticker']))
        if scope=='Global':
            for t,n in GLOBAL.get(cat,{}).items():labels.setdefault(t,n)
        for t in labels:
            if t not in p:p[t]=np.nan
        for t,n in list(labels.items()):
            if list(labels.values()).count(n)>1:labels[t]=n+' ('+t+')'
        end=p.index.max();q=returns(p,end).sort_values(period,ascending=ascending,na_position='last');st.caption(f'As of {end.date()} · {q[period].notna().sum()} of {len(q)} exposures with selected-period returns')
        chosen=st.multiselect('Exposures',list(q.index),default=list(q.index),format_func=lambda t:labels[t],key=f'{scope}:{cat}:selection')
        q=q.loc[q.index.intersection(chosen,sort=False)];v=q[period]*100
        if not chosen:
            st.info('Select at least one exposure to display charts.');continue
        def show(f,title,height):
            f.update_layout(title=title,height=height,template='plotly_dark',paper_bgcolor='#142131',plot_bgcolor='#142131',margin=dict(l=15,r=25,t=55,b=35));st.plotly_chart(f,use_container_width=True,key=f'{scope}:{cat}:{title}')
        show(go.Figure(go.Bar(x=v,y=[labels[t] for t in v.index],orientation='h',marker_color=['#65b99d' if x>=0 else '#d18b88' for x in v],text=[f'{x:+.2f}%' if pd.notna(x) else 'N/A' for x in v])).update_yaxes(autorange='reversed'),'Market Leadership by Exposure',max(300,32*len(q)+100))
        st.subheader('Return Quilt (%)');table=q.rename(index=labels)*100;st.dataframe(table.style.format('{:+.2f}',na_rep='N/A').map(lambda v: 'background-color: #245448' if pd.notna(v) and v>0 else 'background-color: #633b40' if pd.notna(v) and v<0 else ''),use_container_width=True,key=f'{scope}:{cat}:quilt')
        start=st.date_input('History start',max(p.index.min(),end-pd.DateOffset(years=1)).date(),min_value=p.index.min().date(),max_value=end.date(),key=f'{scope}:{cat}:start');hist=p.loc[pd.Timestamp(start):,chosen];f=go.Figure()
        for t in chosen:
            s=hist[t].dropna()
            if len(s):f.add_scatter(x=s.index,y=s/s.iloc[0]*100,name=labels[t],mode='lines',connectgaps=False)
        show(f,'Historical Performance · indexed to 100',450)
        dates=hist.resample('W-FRI').last().index;dates=dates[dates<=end];ranks=pd.DataFrame({dt:returns(p,dt)[period].rank(ascending=False,method='min') for dt in dates}).T;f=go.Figure()
        for t in chosen:
            if t in ranks:f.add_scatter(x=ranks.index,y=ranks[t],name=labels[t],mode='lines',connectgaps=False)
        f.update_yaxes(autorange='reversed');show(f,'Historical Leadership · rank 1 is highest',400)
        st.dataframe(pd.DataFrame({'Exposure':[labels[t] for t in q.index],'Positive horizons':(q.gt(0).sum(axis=1)/q.notna().sum(axis=1)).values}).style.format({'Positive horizons':'{:.0%}'},na_rep='N/A'),hide_index=True)
        with st.expander('Source instruments and coverage'):
            st.dataframe(pd.DataFrame([{'Exposure':labels[t],'Ticker':t,'Return basis':d.loc[d.ticker.eq(t),'return_basis'].iloc[-1] if 'return_basis' in d and t in set(d.ticker) else 'Unavailable'} for t in labels]),hide_index=True)
    except Exception as exc:
        st.error(f'{scope} {cat} rotation could not render: {type(exc).__name__}: {exc}')
