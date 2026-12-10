"""Compact, table-first exposure research workspace."""
import inspect
import logging
import pandas as pd
import streamlit as st
import plotly.express as px
from rotation.exposure_leadership import analyze
from rotation.money_flow import PERIODS


def render(reader,ref,manifest,scope,cat,links,companies,rows,columns,key):
    a,b,c=st.columns([2,1,1])
    view=a.selectbox('Research view',['All companies','Emerging & recovering','Weakening leaders','Rank migration','Money flow','Company history'],key=key+'-research-view')
    level=b.selectbox('Compare against',['Factor','Sector','Industry','Market'],index=0 if cat=='sector' else 1,key=key+'-peer')
    period=c.selectbox('Return / rank window',list(PERIODS),index=2,key=key+'-period')
    prefix='holdings/india-prices-' if scope=='India' else 'holdings/us-shared-prices-'
    paths=sorted(p for p in manifest['files'] if p.startswith(prefix))
    if not paths: st.info('Published price history unavailable.'); return
    prices=pd.concat([reader.read(ref,manifest,p) for p in paths],ignore_index=True)
    # Detect a mixed deployment before invoking an incompatible backend.
    if 'coverage_anchor' not in inspect.signature(analyze).parameters:
        st.error('Leadership backend is outdated. Deploy rotation/exposure_leadership.py together with frontend/exposure_leadership.py, then reboot the app.')
        logging.getLogger(__name__).error('Incompatible leadership backend: %s %s', inspect.getfile(analyze), inspect.signature(analyze))
        return
    try:
        z,h=analyze(prices[prices.ticker.isin(links.ticker)],links,level,period,coverage_anchor=scope=='USA')
    except TypeError:
        logging.getLogger(__name__).exception('Leadership calculation TypeError; backend=%s', inspect.getfile(analyze))
        st.error('Leadership calculation failed. The full TypeError and loaded backend path are in the app logs. Other dashboard views remain available.')
        return
    if z.empty: st.info('Verified peer groups or price history unavailable.'); return
    groups=(columns if cat=='sector' else rows) if level=='Factor' else (rows if cat=='sector' else columns) if level=='Sector' else []
    z=z[z.ticker.isin(companies.ticker)]
    if groups: z=z[z.group.isin(groups)]
    if z.empty: st.info('No verified peer relationships in selection.'); return
    sector=links[links.level.eq('Sector')][['ticker','group']].drop_duplicates('ticker').rename(columns={'group':'Sector'})
    z=z.merge(sector,on='ticker',how='left')
    emerging=z.Lifecycle.isin(['Emerging leader','Recovering'])
    weakening=z.Lifecycle.eq('Deteriorating leader')
    k=st.columns(5)
    for col,label,value in zip(k,['Companies','Leaders','Laggers','Emerging / recovering','Weakening'],[companies.ticker.nunique(),z.Status.eq('Leader').sum(),z.Status.eq('Lagger').sum(),emerging.sum(),weakening.sum()]): col.metric(label,int(value))
    st.caption(f'{h.Date.max().date()} · {len(z)} peer relationships · {z.ticker.nunique()} companies with peer membership · {z.Status.eq("Unavailable").sum()} unavailable relationships · Counts other than Companies refer to relationships.')
    latest=z['Latest published price date'].max()
    anchor=z['Analysis date'].max()
    if anchor<latest:
        st.warning(f'Common comparison session: {anchor.date()}; newest published price: {latest.date()}. Recent acquisition is incomplete. Rankings use the latest well-covered session, not live prices.')
    st.caption(f"Selected window coverage: {z.Status.ne('Unavailable').sum()}/{len(z)} relationships. Missing observations are not filled.")
    if view=='Emerging & recovering': z=z[emerging]
    elif view=='Weakening leaders': z=z[weakening]
    with st.expander('Search and filters'):
        a,b=st.columns(2)
        query=a.text_input('Company name or ticker',key=key+'-search')
        status=b.multiselect('Leadership status',['Leader','Lagger','Neutral','Unavailable'],key=key+'-status')
    if query: z=z[z.name.astype(str).str.contains(query,case=False,regex=False)|z.ticker.astype(str).str.contains(query,case=False,regex=False)]
    if status: z=z[z.Status.isin(status)]
    if z.empty: st.info('No matching relationships.'); return
    fields=['name','group','Lifecycle','Status','Price availability','Latest security price date','Covered peers']
    if view=='Rank migration': fields+=['Prior 6M','Prior 3M','Prior 1M','Percentile','Change 3M','Covered peers']
    elif view=='Money flow':
        path='flow/'+scope.lower()+'-latest.parquet'
        if path not in manifest['files']: st.info('Money flow snapshot unavailable.'); return
        f=reader.read(ref,manifest,path); cols=[x for x in ['ticker','as_of','CMF_1W','CMF_1M','CMF_3M','RVOL'] if x in f]
        z=z.merge(f[cols].drop_duplicates('ticker'),on='ticker',how='left'); fields+=cols[1:]
    else: fields+=list(dict.fromkeys(['Relative '+period,'Relative 1M','Relative 3M','Relative 6M','Relative 1Y','Change 3M']))
    sort='Relative '+period if view=='All companies' else 'Change 3M'
    z=z.sort_values(sort,ascending=view=='Weakening leaders',na_position='last')
    if view=='Company history':
        t=st.selectbox('Company',sorted(z.ticker.unique()),format_func=lambda t: str(z.loc[z.ticker.eq(t),'name'].iloc[0])+' ('+str(t)+')',key=key+'-history-ticker')
        z=z[z.ticker.eq(t)]
        q=h[h.ticker.eq(t)&h.group.isin(z.group)].sort_values('Date')
        fig=px.line(q,x='Date',y='Percentile',color='group',markers=True); fig.update_yaxes(range=[0,100]); fig.update_layout(height=280,margin=dict(l=10,r=10,t=10,b=10)); st.plotly_chart(fig,use_container_width=True)
    table=z[[f for f in dict.fromkeys(fields) if f in z]].rename(columns={'name':'Company','group':'Peer group','Change 3M':'Rank change (3M)'}).copy()
    # price_returns already produces percentage units; relative returns are percentage points.
    formats={f:st.column_config.NumberColumn(format='%.2f%%' if f.startswith('Relative ') else '%.1f') for f in table.select_dtypes(include='number').columns}
    st.caption('Relative returns are percentage-point differences against covered peers.')
    st.dataframe(table,height=380,hide_index=True,use_container_width=True,column_config=formats)
    a,b=st.columns([1,2]); a.download_button('Download results',z.to_csv(index=False),f'{scope}-{cat}-leadership.csv','text/csv',key=key+'-lead-csv')
    with b.expander('How to interpret this view'):
        st.write('Returns are relative to covered equal-weight peers, not official index returns. Higher percentile is stronger; rank change is in percentile points. Historical ranks use current memberships. Lifecycle rules are exploratory and not backtested. Money flow is a pressure proxy; valuation is not available. Company returns in CSV are percentages (10 means 10%); relative returns are percentage-point differences (10 means 10 percentage points).')
