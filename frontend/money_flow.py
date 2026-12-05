import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from rotation.money_flow import PERIODS,screen
from rotation.flow_dashboard import aggregate


def render(reader,ref,manifest,scope):
    st.header(f'{scope} · Money Flow Intelligence')
    prefix=f'flow/{scope.lower()}'
    def load(suffix):
        paths=sorted(k for k in manifest['files'] if k.startswith(prefix+suffix))
        return pd.concat([reader.read(ref,manifest,k) for k in paths],ignore_index=True) if paths else pd.DataFrame()
    data=load('-latest')
    if data.empty:
        st.info('Money flow requires a new OHLCV warehouse extraction and publication.');return
    links=load('-mapping'); advanced=not links.empty and 'Turnover_1M' in data
    currency='₹ crore' if scope=='India' else '$ million'; scale=1e7 if scope=='India' else 1e6
    a,b,c=st.columns(3)
    anchor=a.selectbox('Anchor timeframe',list(PERIODS),index=2,key=scope+'flow_anchor')
    selected=b.multiselect('Watchlist (empty = all mapped holdings)',sorted(data.ticker.unique()),key=scope+'flow_watch')
    hide=c.checkbox('Exclude contracting volume',key=scope+'flow_hide')
    f=screen(data[data.ticker.isin(selected)] if selected else data,anchor)
    if hide:f=f[f.RVOL.ge(1)]
    st.caption(f'As of {data.as_of.max()} · {currency} · Estimated trading pressure, not observed capital transfers. Current membership backcast; not point-in-time.')
    if advanced:
        level=st.radio('Group by',['Sector','Industry','Factor'],horizontal=True,key=scope+'flow_level')
        m=links[links.level.eq(level)&links.ticker.isin(f.ticker)]
        groups=st.multiselect('Focus groups',sorted(m.group.unique()),key=scope+'flow_groups_'+level)
        if groups:
            m=m[m.group.isin(groups)];f=f[f.ticker.isin(m.ticker)]
        valid=f[f['Net flow'].notna()]; cols=st.columns(5)
        def fmt(x):return f'{x/scale:,.1f}' if pd.notna(x) else 'Unavailable'
        for col,label,val in zip(cols,['Positive pressure','Negative pressure','Net pressure','Accumulation breadth','Coverage'],[fmt(valid['Positive_'+anchor].sum(min_count=1)),fmt(valid['Negative_'+anchor].sum(min_count=1)),fmt(valid['Net flow'].sum(min_count=1)),f'{valid["CMF_"+anchor].gt(.05).mean():.1%}' if len(valid) else 'Unavailable',f'{len(valid):,}/{len(f):,}']):col.metric(label,val)
        g=aggregate(f,m,anchor)
        if not g.empty:
            st.subheader('Where is money flowing?')
            g['Flow']=g['Net flow']/scale;g['Direction']=g.Flow.map(lambda x:'Positive' if x>=0 else 'Negative')
            fig=px.bar(g.sort_values('Flow'),x='Flow',y='group',orientation='h',color='Direction',color_discrete_map={'Positive':'#34D399','Negative':'#F87171'},labels={'Flow':currency,'group':''},hover_data=['covered','members','Breadth']);fig.update_layout(height=max(350,25*len(g)),showlegend=False);st.plotly_chart(fig,use_container_width=True)
            st.subheader('Eight-period normalized flow')
            heat=g.set_index('group')[list(PERIODS)];fig=go.Figure(go.Heatmap(z=heat.values,x=list(heat.columns),y=list(heat.index),colorscale=['#F87171','#334155','#34D399'],zmin=-.2,zmax=.2,colorbar=dict(title='Normalized flow')));fig.update_layout(height=max(350,26*len(g)));st.plotly_chart(fig,use_container_width=True)
            st.caption('Group flow is turnover-weighted, not company CMF. Factor memberships overlap; do not sum factor totals.')
            st.dataframe(g.drop(columns=['Direction']),hide_index=True,use_container_width=True)
            st.subheader('Flow and volume expansion')
            q=g.dropna(subset=[anchor,'Relative turnover','Flow']).copy();q['Magnitude']=q.Flow.abs()
            if not q.empty:
                fig=px.scatter(q,x=anchor,y='Relative turnover',size='Magnitude',hover_name='group',color='Direction',color_discrete_map={'Positive':'#34D399','Negative':'#F87171'});fig.add_vline(x=.05);fig.add_vline(x=-.05);fig.add_hline(y=1.15);st.plotly_chart(fig,use_container_width=True)
        st.subheader('Company flow concentration')
        tree=f.merge(links[links.level.eq('Sector')][['ticker','group','name']],on='ticker',how='left');tree=tree[tree['Net flow'].notna() & tree['Net flow'].ne(0)].copy();tree['Magnitude']=tree['Net flow'].abs();tree['group']=tree.group.fillna('Unclassified');tree['name']=tree.name.fillna(tree.ticker)
        if not tree.empty:st.plotly_chart(px.treemap(tree,path=['group','ticker'],values='Magnitude',color='CMF_'+anchor,color_continuous_scale=['#F87171','#334155','#34D399'],range_color=[-.2,.2],hover_data=['name','Net flow','RVOL']),use_container_width=True)
        if not selected and not hide:
            h=load('-history');h=h[h.level.eq(level)] if not h.empty else h
            if groups and not h.empty:h=h[h.group.isin(groups)]
            if not h.empty:
                choices=st.multiselect('Historical groups',sorted(h.group.unique()),default=sorted(h.group.unique())[:3],key=scope+'flow_history_'+level);h=h[h.group.isin(choices)].sort_values('date');h['Cumulative flow']=h.groupby('group').money.cumsum()/scale
                st.plotly_chart(px.line(h,x='date',y='Cumulative flow',color='group',labels={'Cumulative flow':currency},title='Cumulative historical pressure · current members'),use_container_width=True)
        else:st.caption('Group history is available for the full universe only; watchlist and volume filters are not applied to stored history.')
    else:st.info('Group analytics will appear after the next enhanced publication. Latest company screening remains available.')
    cols=st.columns(4)
    for col,label in zip(cols,['Strong Momentum','Early Rotation','Buffered Exit','Extended flow']):col.metric(label,int(f[label].eq(True).sum()))
    status=st.multiselect('Signal filter',sorted(f.Status.unique()),key=scope+'flow_status');view=f[f.Status.isin(status)] if status else f
    st.subheader('Ranked company screener')
    table=view[['ticker','RVOL','Net flow']+['CMF_'+p for p in PERIODS]+['Status','Volume flag','Extended flow','last_date','sessions']].copy();table['Net flow']/=scale;table=table.rename(columns={'Net flow':f'Net flow ({currency})','ticker':'Ticker'})
    st.dataframe(table,hide_index=True,use_container_width=True,column_config={'RVOL':st.column_config.NumberColumn(format='%.2f'),**{'CMF_'+p:st.column_config.NumberColumn(p,format='%.3f') for p in PERIODS}})
    st.download_button('Download full metrics',view.to_csv(index=False),f'{scope}-money-flow.csv','text/csv')
    if advanced and len(view):
        ticker=st.selectbox('Company historical inspector',['Select company']+sorted(view.ticker.unique()),key=scope+'flow_company')
        if ticker!='Select company':
            h=load('-company-');h=h[h.ticker.eq(ticker)].sort_values('date') if not h.empty else h
            if not h.empty:
                h['Cumulative flow']=h.money.cumsum()/scale;h['Daily flow']=h.money/scale
                st.plotly_chart(px.bar(h,x='date',y='Daily flow',title=ticker+' · daily pressure'),use_container_width=True)
                st.plotly_chart(px.line(h,x='date',y='Cumulative flow'),use_container_width=True)
                for p,n in [('1W',5),('1M',21),('3M',63)]:h[p]=h.signed_volume.rolling(n).sum()/h.volume.rolling(n).sum().replace(0,float('nan'))
                st.plotly_chart(px.line(h,x='date',y=['1W','1M','3M'],title='Historical normalized CMF'),use_container_width=True)
    with st.expander('Methodology and coverage'):
        st.write('CMF = signed share volume / share volume. Net flow = multiplier × raw close × volume. RVOL = 20-session / 50-session average volume. Group normalized flow uses monetary turnover weighting. Positive and negative pressure sum daily signed observations. Missing observations are not zero. Current memberships are used for history; thresholds are user-supplied, not independently backtested.')
