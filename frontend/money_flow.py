"""Money flow dashboard: monetary direction first, signals second."""
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from rotation.money_flow import PERIODS, screen
from rotation.flow_dashboard import aggregate

GREEN, RED, BLUE = '#34D399', '#F87171', '#60A5FA'


def render(reader, ref, manifest, scope):
    st.header(f'{scope} · Money Flow Intelligence')
    prefix = f'flow/{scope.lower()}'
    def load(suffix):
        paths = sorted(k for k in manifest['files'] if k.startswith(prefix+suffix))
        return pd.concat([reader.read(ref,manifest,k) for k in paths],ignore_index=True) if paths else pd.DataFrame()
    data = load('-latest')
    if data.empty:
        st.info('Money flow requires a new OHLCV warehouse extraction and publication.'); return
    links = load('-mapping')
    currency, scale = ('₹ crore',1e7) if scope=='India' else ('$ million',1e6)
    key = scope+'flow_'
    a,b,c = st.columns([2,3,1])
    anchor = a.radio('Analysis period',list(PERIODS),index=2,horizontal=True,key=key+'anchor')
    watch = b.multiselect('Companies · empty means all',sorted(data.ticker.unique()),key=key+'watch')
    hide = c.checkbox('RVOL ≥ 1',key=key+'hide')
    f = screen(data[data.ticker.isin(watch)] if watch else data,anchor)
    if hide: f=f[f.RVOL.ge(1)]
    required = {'Turnover20','Turnover50'} | {k+'_'+p for p in PERIODS for k in ['Turnover','Positive','Negative']}
    advanced = not links.empty and {'ticker','level','group','name'}.issubset(links.columns) and required.issubset(data.columns)
    st.caption(f'Comparison session: {data.as_of.max()} · Latest observed session: {data.get("latest_observed",data.as_of).max()} · {currency} · Estimated trading pressure, not actual fund transfers.')
    if 'data_status' not in data: st.warning('Legacy flow snapshot: automated republication required for synchronized coverage repair.')
    elif data.as_of.max()<data.latest_observed.max(): st.warning('Using a common historical session for fair comparisons. Newer prices are incomplete; these are not current-session signals.')
    level, groups, m = 'Sector', [], pd.DataFrame()
    if advanced:
        a,b=st.columns([1,2]); level=a.radio('Explore by',['Sector','Industry','Sectoral Index','Factor'],horizontal=True,key=key+'level')
        m=links[links.level.eq(level)&links.ticker.isin(f.ticker)].drop_duplicates(['ticker','group'])
        groups=b.multiselect('Focus groups',sorted(m.group.unique()),key=key+'groups_'+level)
        if groups:
            m=m[m.group.isin(groups)]; f=f[f.ticker.isin(m.ticker)]
    if advanced and level in ('Sector','Industry'):
        unresolved=m.group.str.contains('not available|Conflicting|Unclassified',case=False,regex=True)
        st.caption(f'{level} classification coverage: {m.loc[~unresolved,"ticker"].nunique()}/{f.ticker.nunique()} companies. India uses broad company-master classifications; detailed industries require a separate verified source.')
        if unresolved.any():
            with st.expander('Classification exceptions'):
                st.dataframe(m.loc[unresolved,['ticker','name','group']],hide_index=True)
    valid=f[f['Net flow'].notna()]; cmf=valid['CMF_'+anchor].dropna()
    def fmt(x): return f'{x/scale:+,.1f}' if pd.notna(x) else 'Unavailable'
    cols=st.columns(5)
    pos=valid['Positive_'+anchor].sum(min_count=1) if advanced else valid['Net flow'].clip(lower=0).sum(min_count=1)
    neg=valid['Negative_'+anchor].sum(min_count=1) if advanced else valid['Net flow'].clip(upper=0).sum(min_count=1)
    for col,label,value in zip(cols,['Positive pressure' if advanced else 'Positive company nets','Negative pressure' if advanced else 'Negative company nets','Net pressure','Accumulation breadth','Coverage'],[fmt(pos),fmt(neg),fmt(valid['Net flow'].sum(min_count=1)),f'{cmf.gt(.05).mean():.1%}' if len(cmf) else 'Unavailable',f'{len(valid):,}/{len(f):,}']): col.metric(label,value)
    if valid.empty: st.warning('No eligible money flow for this selection and period. See Data health for coverage; missing values are not zero.')
    if not advanced: st.caption('Positive/negative cards sum company period nets, not daily gross pressure. Group mapping or enhanced turnover fields are missing; company analysis is still available.')
    names=links[['ticker','name']].drop_duplicates('ticker') if {'ticker','name'}.issubset(links.columns) else pd.DataFrame(columns=['ticker','name'])
    f=f.merge(names,on='ticker',how='left'); f['Company']=f.name.fillna(f.ticker)+' · '+f.ticker
    def bars(frame,label,title):
        z=frame.dropna(subset=['Net flow']).copy(); z['Flow']=z['Net flow']/scale
        z['Direction']=z.Flow.ge(0).map({True:'Positive',False:'Negative'})
        fig=px.bar(z.sort_values('Flow'),x='Flow',y=label,color='Direction',orientation='h',color_discrete_map={'Positive':GREEN,'Negative':RED},labels={'Flow':currency,label:''},title=title)
        fig.update_layout(height=max(300,28*len(z)+80),showlegend=False,margin=dict(l=10,r=15,t=45,b=10)); fig.add_vline(x=0,line_color='#94A3B8'); st.plotly_chart(fig,use_container_width=True)
    overview, history, signals, companies, health=st.tabs(['Flow overview','Historical flow','Signals','Company explorer','Data health'])
    with overview:
        st.subheader('Where is money flowing?')
        if advanced and not m.empty:
            g=aggregate(f,m,anchor)
            bars(g,'group',f'{level} net monetary pressure')
            st.caption('Sectoral index and factor memberships overlap; their totals are not additive. Group normalized flow is turnover-weighted, not company CMF.')
            metric=st.radio('Heatmap metric',['Normalized flow','Net monetary flow'],horizontal=True,key=key+'heat')
            heat=g.set_index('group')[list(PERIODS)]
            if metric=='Net monetary flow':
                joined=m.merge(f,on='ticker'); heat=joined.groupby('group')[['Flow_'+p for p in PERIODS]].sum(min_count=1)/scale; heat.columns=list(PERIODS)
            fig=go.Figure(go.Heatmap(z=heat.values,x=list(heat.columns),y=list(heat.index),colorscale=['#F87171','#334155','#34D399'],zmid=0,colorbar=dict(title=currency if metric=='Net monetary flow' else 'Normalized'))); fig.update_layout(height=max(320,30*len(heat)+100)); st.plotly_chart(fig,use_container_width=True)
            st.dataframe(g,hide_index=True,use_container_width=True)
        left,right=st.columns(2)
        with left: bars(f[f['Net flow']>0].nlargest(12,'Net flow'),'Company','Largest positive company flows')
        with right: bars(f[f['Net flow']<0].nsmallest(12,'Net flow'),'Company','Largest negative company flows')
        q=f.dropna(subset=['Net flow','RVOL','CMF_'+anchor]).copy(); q['Magnitude']=q['Net flow'].abs()/scale
        if not q.empty and q.Magnitude.max()>0:
            fig=px.scatter(q,x='CMF_'+anchor,y='RVOL',size='Magnitude',hover_name='Company',labels={'CMF_'+anchor:f'{anchor} Chaikin Money Flow','RVOL':'Relative Volume (20 / 50 sessions)'},color='Status',title='Company flow vs volume expansion',color_discrete_map={'Strong momentum':GREEN,'Early rotation':BLUE,'Money leaving':RED});
            for x in [-.05,.05,.15]: fig.add_vline(x=x,line_dash='dot')
            for y in [1,1.15,1.25]: fig.add_hline(y=y,line_dash='dot')
            st.plotly_chart(fig,use_container_width=True)
        tree=f[f['Net flow'].notna()&f['Net flow'].ne(0)].copy(); tree['Magnitude']=tree['Net flow'].abs()/scale
        if advanced:
            sector=links[links.level.eq('Sector')][['ticker','group']].drop_duplicates('ticker'); tree=tree.merge(sector,on='ticker',how='left'); tree['group']=tree.group.fillna('Unclassified')
        if not tree.empty: st.plotly_chart(px.treemap(tree,path=(['group','Company'] if advanced else ['Company']),values='Magnitude',color='CMF_'+anchor,labels={'CMF_'+anchor:f'{anchor} Chaikin Money Flow'},color_continuous_scale=[RED,'#334155',GREEN],range_color=[-.2,.2],title='Flow concentration · size = absolute monetary pressure'),use_container_width=True)
    with history:
        if watch or hide: st.info('Stored group history uses the full universe. Clear watchlist and volume filters to view it.')
        else:
            h=load('-history')
            if not h.empty:
                h=h[h.level.eq(level)]; h=h[h.group.isin(groups)] if groups else h
                choices=st.multiselect('Historical groups',sorted(h.group.unique()),default=sorted(h.group.unique())[:3],key=key+'history_'+level)
                h=h[h.group.isin(choices)].sort_values('date'); h['Cumulative flow']=h.groupby('group').money.cumsum()/scale
                st.plotly_chart(px.line(h,x='date',y='Cumulative flow',color='group',title='Cumulative pressure · current membership',labels={'Cumulative flow':currency}),use_container_width=True)
            else: st.info('Historical group dataset is not published.')
    with signals:
        labels=['Strong Momentum','Early Rotation','Buffered Exit','Extended flow']; cols=st.columns(4)
        for col,label in zip(cols,labels): col.metric(label,int(f[label].eq(True).sum()))
        signal=st.radio('Inspect signal',labels,horizontal=True,key=key+'signal'); st.dataframe(f.loc[f[signal].eq(True),['Company','Net flow','RVOL','CMF_'+anchor,'Status']],hide_index=True,use_container_width=True)
        st.caption('Signals can overlap. Extended flow is a warning, not an exclusion. Thresholds are not independently backtested.')
    with companies:
        status=st.multiselect('Signal filter',sorted(f.Status.unique()),key=key+'status'); view=f[f.Status.isin(status)] if status else f
        table=view[['Company','RVOL','Net flow']+['CMF_'+p for p in PERIODS]+['Status','Volume flag','last_date','sessions']+[k for k in ['data_status','latest_security_date','as_of'] if k in view]].copy(); table['Net flow']/=scale; table=table.rename(columns={'Net flow':f'Net flow ({currency})'})
        st.dataframe(table,hide_index=True,use_container_width=True,column_config={'RVOL':st.column_config.NumberColumn(format='%.2f'),**{'CMF_'+p:st.column_config.NumberColumn(p,format='%.3f') for p in PERIODS}})
        with st.expander('Latest available per company (different dates; not comparable rankings)'):
            individual=load('-individual')
            if not individual.empty:
                individual=individual[individual.ticker.isin(view.ticker)].merge(names,on='ticker',how='left')
                st.dataframe(individual[['ticker','name','as_of','data_status','RVOL']+['CMF_'+p for p in PERIODS]],hide_index=True,use_container_width=True)
            else: st.info('Available after the next successful publication.')
        st.download_button('Download full metrics',view.to_csv(index=False),f'{scope}-money-flow.csv','text/csv')
        ticker=st.selectbox('Company historical inspector',['Select company']+sorted(view.ticker.unique()),key=key+'company')
        if ticker!='Select company':
            h=load('-company-'); h=h[h.ticker.eq(ticker)].sort_values('date') if not h.empty else h
            if h.empty: st.info('Company history is not published for this security.')
            else:
                h['Daily flow']=h.money/scale; h['Cumulative flow']=h.money.cumsum()/scale
                st.plotly_chart(px.bar(h,x='date',y='Daily flow',title=ticker+' · daily pressure'),use_container_width=True); st.plotly_chart(px.line(h,x='date',y='Cumulative flow'),use_container_width=True)
                for p,n in [('1W',5),('1M',21),('3M',63)]: h[p]=h.signed_volume.rolling(n).sum()/h.volume.rolling(n).sum().replace(0,float('nan'))
                st.plotly_chart(px.line(h,x='date',y=['1W','1M','3M'],title='Historical normalized CMF'),use_container_width=True)
    with health:
        st.dataframe(pd.DataFrame({'Period':list(PERIODS),'Available':[int(f['CMF_'+p].notna().sum()) for p in PERIODS],'Missing':[int(f['CMF_'+p].isna().sum()) for p in PERIODS]}),hide_index=True)
        if 'data_status' in f: st.dataframe(f[['Company','data_status','as_of','latest_security_date','sessions']],hide_index=True)
        st.write('Publication generation:',manifest.get('generation','Unknown'))
        st.write('Missing enhanced columns:',', '.join(sorted(required-set(data.columns))) or 'None')
        st.write('Mapping rows:',len(links)); st.write('Published flow files:',sorted(k for k in manifest['files'] if k.startswith(prefix)))
        st.caption('What / How / Why: Common comparison uses the newest of ten observed sessions with at least 95% of peak observed coverage. This preserves fair historical comparisons during staggered updates; individual dates are separate. Missing exchange sessions still require recovery.')
        st.caption('Historical membership is current, not point-in-time. Missing data is not zero. CMF uses signed share volume; group normalization uses monetary turnover. RVOL is 20/50-session average volume.')
