import pandas as pd
import streamlit as st
import plotly.express as px
from rotation.exposure_leadership import analyze
from rotation.money_flow import PERIODS


def render(reader,ref,manifest,scope,cat,links,companies,rows,columns,key):
    a,b=st.columns(2)
    level=a.selectbox('Peer comparison',['Factor','Sector','Industry','Market'],index=0 if cat=='sector' else 1,key=key+'-peer')
    period=b.selectbox('Performance / rank window',list(PERIODS),index=2,key=key+'-period')
    workspace=st.radio('Analysis workspace',['Overview','Emerging opportunities','Deteriorating leaders','Rank migration','Money flow','Company history'],horizontal=True,key=key+'-workspace')
    prefix='holdings/india-prices-' if scope=='India' else 'holdings/us-shared-prices-'
    paths=sorted(p for p in manifest['files'] if p.startswith(prefix))
    if not paths: st.info('Published price history unavailable.'); return
    prices=pd.concat([reader.read(ref,manifest,p) for p in paths],ignore_index=True)
    prices=prices[prices.ticker.isin(links.ticker)]
    z,h=analyze(prices,links,level,period)
    if z.empty: st.info('Verified peer groups or price history unavailable.'); return
    groups=(columns if cat=='sector' else rows) if level=='Factor' else (rows if cat=='sector' else columns) if level=='Sector' else []
    z=z[z.ticker.isin(companies.ticker)]
    if groups: z=z[z.group.isin(groups)]
    if z.empty: st.info('No verified peer relationships in selection.'); return
    sector=links[links.level.eq('Sector')][['ticker','group']].drop_duplicates('ticker').rename(columns={'group':'Sector'})
    z=z.merge(sector,on='ticker',how='left')
    st.caption(f'As of {h.Date.max().date()} · {level} peer average · {period} window')
    k=st.columns(4)
    for col,label,value in zip(k,['Companies','Peer relationships','Leaders','Laggers'],[z.ticker.nunique(),len(z),int(z.Status.eq('Leader').sum()),int(z.Status.eq('Lagger').sum())]): col.metric(label,value)
    st.caption(f"Neutral: {z.Status.eq('Neutral').sum()} · Unavailable: {z.Status.eq('Unavailable').sum()} · Leader/lagger counts are relationships.")
    with st.expander('Refine results',expanded=False):
        a,b=st.columns(2)
        status=a.multiselect('Leadership status',sorted(z.Status.unique()),key=key+'-status'); stages=b.multiselect('Lifecycle',sorted(z.Lifecycle.unique()),key=key+'-stage')
    if status: z=z[z.Status.isin(status)]
    if stages: z=z[z.Lifecycle.isin(stages)]
    if workspace=='Emerging opportunities': z=z[z.Lifecycle.isin(['Emerging leader','Recovering'])]
    if workspace=='Deteriorating leaders': z=z[z.Lifecycle.eq('Deteriorating leader')]
    flowpath='flow/'+scope.lower()+'-latest.parquet'
    if workspace=='Money flow':
        if flowpath in manifest['files']:
            f=reader.read(ref,manifest,flowpath); fields=[x for x in ['ticker','as_of','CMF_1W','CMF_1M','CMF_3M','RVOL'] if x in f]
            z=z.merge(f[fields].drop_duplicates('ticker'),on='ticker',how='left'); st.caption('Money flow is the latest published pressure proxy; check its as-of date separately.')
        else: st.info('Money flow snapshot unavailable.')
    if z.empty: st.info('No matching relationships.'); return
    if workspace=='Overview':
        q=z.groupby(['Sector','Status']).size().reset_index(name='Relationships'); fig=px.bar(q,x='Relationships',y='Sector',color='Status',orientation='h',color_discrete_map={'Leader':'#34D399','Lagger':'#F87171','Neutral':'#94A3B8','Unavailable':'#64748B'},title='Sector leadership breakdown'); fig.update_layout(height=300,margin=dict(l=5,r=5,t=35,b=5),legend=dict(orientation='h',y=-0.2)); st.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False})
    if workspace=='Company history':
        t=st.selectbox('Company',sorted(z.ticker.unique()),key=key+'-history-ticker'); q=h[h.ticker.eq(t)&h.group.isin(z.loc[z.ticker.eq(t),'group'])].sort_values('Date'); fig=px.line(q,x='Date',y='Percentile',color='group',title='Historical peer rank percentile'); fig.update_yaxes(range=[0,100]); fig.update_layout(height=320); st.plotly_chart(fig,use_container_width=True)
    fields=['name','ticker','Sector','group','Status','Lifecycle']
    fields+= (['Rank','Covered peers','Percentile','Prior 1M','Prior 3M','Prior 6M','Change 1M','Change 3M','Change 6M'] if workspace=='Rank migration' else ['as_of','CMF_1W','CMF_1M','CMF_3M','RVOL'] if workspace=='Money flow' else ['Relative '+p for p in ['1W','1M','3M','6M','1Y']]+['Change 3M'])
    sort='Change 3M' if workspace!='Overview' else 'Relative '+period
    z=z.sort_values(sort,ascending=workspace=='Deteriorating leaders',na_position='last')
    table=z[[f for f in fields if f in z]].rename(columns={'name':'Company','group':'Peer group'}).copy()
    for field in table.columns:
        if field.startswith('Relative '): table[field]=table[field]*100
    formats={f:st.column_config.NumberColumn(format='%.2f%%' if f.startswith('Relative ') else '%.1f') for f in table.select_dtypes(include='number').columns}
    st.dataframe(table,height=320,hide_index=True,use_container_width=True,column_config=formats)
    st.download_button('Download leadership analysis',z.to_csv(index=False),f'{scope}-{cat}-leadership.csv','text/csv',key=key+'-lead-csv')
    with st.expander('Methodology and limitations'):
        st.write('Equal-weight covered peer average, not official index return. Current memberships applied historically; ranks use the same selected window at each date. Lifecycle rules are exploratory, not backtested. Fundamental valuation is unavailable; recovery is not evidence of undervaluation. CSV returns are decimal fractions.')
