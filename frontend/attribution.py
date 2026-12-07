"""Shared holdings attribution explorer using existing immutable publication."""
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from rotation.attribution import attribution,price_returns
from rotation.money_flow import PERIODS


def render(reader,ref,manifest,scope):
    st.header(f'{scope} · Leadership & Attribution')
    def load(prefix):
        paths=sorted(k for k in manifest['files'] if k.startswith(prefix))
        return pd.concat([reader.read(ref,manifest,k) for k in paths],ignore_index=True) if paths else pd.DataFrame()
    prefix='flow/'+scope.lower()
    links=load(prefix+'-mapping'); flow=load(prefix+'-latest')
    if links.empty or flow.empty:
        st.info('Attribution requires the enhanced Money Flow publication.'); return
    prices=load('holdings/india-prices-' if scope=='India' else 'holdings/us-shared-prices-')
    if prices.empty: st.info('Shared holding price history unavailable.'); return
    end=pd.Timestamp(flow.as_of.max()); key=scope+'attr_'
    st.caption(f'As of {end.date()} · covered equal-weight basket, not official index attribution · current membership, not point-in-time.')
    a,b,d=st.columns([1,2,1]); level=a.selectbox('Group type',['Sector','Industry','Factor'],key=key+'level_v2')
    links=links[links.level.eq(level)]
    if links.empty: st.info('No verified memberships for this group type.'); return
    p=d.selectbox('Period',list(PERIODS),index=2,key=key+'period'); group=b.selectbox('Group',sorted(links.group.unique()),key=key+'group_'+level)
    returns=price_returns(prices[prices.ticker.isin(links.ticker)],end)
    rows=attribution(links,returns,flow); z=rows[rows.group.eq(group)].copy()
    if z.empty: st.warning('Verified classification unavailable for this group.'); return
    z['Company']=z.name+' · '+z.ticker
    c='Contribution_'+p; r='Relative return_'+p; f='Relative flow_'+p; net='Flow_'+p
    cols=st.columns(4); covered=z[c].notna().sum()
    cols[0].metric('Covered basket return',f'{z[c].sum():+.2f}%' if covered else 'Unavailable'); cols[1].metric('Price coverage',f'{covered}/{len(z)}'); cols[2].metric('Flow peer coverage',f'{z[f].notna().sum()}/{len(z)}'); cols[3].metric('Positive contributors',int(z[c].gt(0).sum()))
    def bar(metric,title,unit):
        q=z.dropna(subset=[metric]); q=pd.concat([q.nlargest(6,metric),q.nsmallest(6,metric)]).drop_duplicates('ticker').sort_values(metric)
        if q.empty: st.info(title+' unavailable'); return
        q=q.assign(Direction=q[metric].ge(0).map({True:'Positive',False:'Negative'})); fig=px.bar(q,x=metric,y='Company',color='Direction',orientation='h',color_discrete_map={'Positive':'#34D399','Negative':'#F87171'},title=title,labels={metric:unit}); fig.update_layout(height=380,showlegend=False); st.plotly_chart(fig,use_container_width=True)
    workspace=st.radio('Analysis',['Overview','Movers & Draggers','Relative Leadership','Money Flow','Holding Intelligence'],horizontal=True,key=key+'workspace')
    if workspace in ('Overview','Movers & Draggers'):
        left,right=st.columns(2)
        with left: bar(c,'Performance movers and draggers','Contribution (percentage points)')
        with right:
            q=z.dropna(subset=[r,c])
            if not q.empty:
                fig=px.scatter(q,x=r,y=c,hover_name='Company',color=f if q[f].notna().any() else None,color_continuous_scale=['#F87171','#334155','#34D399'],color_continuous_midpoint=0,title='Leadership versus contribution',labels={r:'Relative return (pp)',c:'Contribution (pp)',f:'Relative flow (pp)'})
                fig.add_hline(y=0); fig.add_vline(x=0); fig.update_layout(height=380); st.plotly_chart(fig,use_container_width=True)
    elif workspace=='Relative Leadership':
        left,right=st.columns(2)
        with left: bar(r,'Relative price leaders and laggards','Relative return (percentage points)')
        with right:
            metric=st.selectbox('Leadership quilt',['Relative return','Contribution','Relative flow'],key=key+'quilt_v2')
            heat=z.set_index('Company')[[metric+'_'+x for x in PERIODS]]; heat.columns=list(PERIODS)
            st.dataframe(heat.style.format('{:+.2f}',na_rep='—').applymap(lambda v: 'color: #34D399' if v>0 else 'color: #F87171' if v<0 else ''),height=350,use_container_width=True)
    elif workspace=='Money Flow':
        left,right=st.columns(2)
        with left: bar(f,'Relative monetary flow leaders and laggards','Peer-excluded flow (percentage points)')
        with right:
            if net in z:
                unit,scale=('₹ crore',1e7) if scope=='India' else ('USD million',1e6); z['Monetary pressure']=z[net]/scale; bar('Monetary pressure','Largest monetary pressure contributors',unit)
    else:
        company=st.selectbox('Holding across groups',sorted(z.ticker),format_func=lambda t:z.loc[z.ticker.eq(t),'Company'].iloc[0],key=key+'holding')
        all_links=load(prefix+'-mapping'); cross=attribution(all_links[all_links.level.isin(['Sector','Industry','Factor'])],price_returns(prices,end),flow)
        st.dataframe(cross.loc[cross.ticker.eq(company),['level','group',c,r,f]],hide_index=True,height=300,use_container_width=True)
    with st.expander('Detailed holdings and export'):
        st.dataframe(z[['Company','Return_'+p,c,r,'Normalized flow_'+p,f]].sort_values(c,ascending=False),hide_index=True,height=320,use_container_width=True)
        st.download_button('Download attribution',z.to_csv(index=False),f'{scope}-attribution.csv','text/csv')
    st.caption('Returns use shared published price series and common market observation endpoints. Equal beginning weights are assigned only to covered holdings. Relative price includes the holding in the basket; relative monetary flow excludes it. Overlapping groups are not additive.')
