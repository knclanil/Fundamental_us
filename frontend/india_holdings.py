"""India holdings intelligence: full-universe calculation, scoped graph rendering."""
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from rotation.holdings import network, FREQUENCIES, multi_comparison, PERFORMANCE_PERIODS
from rotation.hierarchy import PALETTE

@st.cache_data(show_spinner='Calculating all verified relationships…',max_entries=8)
def calculate(mem,prices,indices,benchmark,end,start,frequency):
    return network(mem,prices,indices,benchmark,end,start,frequency)

def render(reader,ref,manifest,scope="India"):
    st.caption('Current observed constituents only • return basis may differ between holdings and references.')
    path=f'holdings/{scope.lower()}-membership.parquet'
    if scope!='India':st.caption('Reported ETF memberships and country/sector classifications • security-level identity, not consolidated issuers • foreign listing prices unavailable until verified mapping.')
    if path not in manifest['files']:
        st.warning('Holdings membership snapshot unavailable. Scheduled warehouse extraction must succeed.');return
    mem=reader.read(ref,manifest,path).dropna(subset=['index_code','isin','symbol'])
    mem=mem[mem.category.str.upper().isin(['SECTOR','FACTOR','COUNTRY'])]
    def load(prefix,columns=None,optional_columns=()):
        parts=[reader.read(ref,manifest,k,columns=columns,optional_columns=optional_columns) for k in manifest['files'] if k.startswith(prefix)]
        if not parts:return pd.DataFrame()
        d=pd.concat(parts);d.date=pd.to_datetime(d.date)
        return d
    prefix=f'holdings/{scope.lower()}-prices-'
    if scope!='India' and any(k.startswith('holdings/us-shared-prices-') for k in manifest['files']):prefix='holdings/us-shared-prices-'
    raw=load(prefix,['ticker','date','price']);d=load(tuple(f'{scope}/{k}/daily-' for k in ('sector','factor','asset','country')),['ticker','date','price'],optional_columns=['benchmark_price'])
    if not raw.empty:raw=raw[raw.ticker.isin(mem.symbol)]
    if d.empty or mem.empty:st.warning('Verified memberships or price history unavailable.');return
    if raw.empty:raw=pd.DataFrame({'date':pd.Series(dtype='datetime64[ns]'),'ticker':pd.Series(dtype=str),'price':pd.Series(dtype=float)})
    prices=raw.pivot_table(index='date',columns='ticker',values='price',aggfunc='last').sort_index()
    indices=d.pivot_table(index='date',columns='ticker',values='price',aggfunc='last').sort_index()
    if scope=='India' and 'NIFTY_500' not in indices and 'benchmark_price' in d:indices['NIFTY_500']=d.groupby('date').benchmark_price.first()
    options=[x for x in {'India':['NIFTY_TOTAL_MARKET','NIFTY_500'],'USA':['VTI','ITOT','SPY'],'Global':['VT','ACWI']}[scope] if x in indices and indices[x].notna().any()]
    if not options:st.warning('Market benchmark unavailable.');return
    a,b,c,e=st.columns(4)
    benchmark=b.selectbox('Benchmark',options);last=indices[benchmark].last_valid_index();first=indices[benchmark].first_valid_index()
    end=pd.Timestamp(c.date_input('As of',last.date(),min_value=first.date(),max_value=last.date()))
    period=a.selectbox('Return period',['3M','1D','1W','1M','6M','YTD','1Y','3Y','5Y','Custom'])
    offsets={'1D':pd.offsets.BDay(1),'1W':pd.DateOffset(weeks=1),'1M':pd.DateOffset(months=1),'3M':pd.DateOffset(months=3),'6M':pd.DateOffset(months=6),'1Y':pd.DateOffset(years=1),'3Y':pd.DateOffset(years=3),'5Y':pd.DateOffset(years=5)}
    start=pd.Timestamp(end.year-1,12,31) if period=='YTD' else pd.Timestamp(a.date_input('Start',min(end.date(),(end-pd.DateOffset(months=3)).date()),max_value=end.date())) if period=='Custom' else end-offsets[period]
    if period=='1D':
        prior=indices[benchmark].dropna().loc[:end];start=prior.index[-2] if len(prior)>1 else start
    frequency=e.selectbox('Rotation frequency',list(FREQUENCIES),index=1)
    nodes,edges=calculate(mem,prices,indices,benchmark,end,start,frequency)
    if not nodes:st.warning('No valid graph relationships.');return
    companies=[k for k,v in nodes.items() if v['kind']=='Company'];indexes=[k for k in nodes if k not in companies]
    a,b,c=st.columns(3)
    focus=a.multiselect('Country / sector / factor focus',indexes,format_func=lambda k:nodes[k]['name'])
    mode=b.selectbox('Highlight',['All','Leading','Improving','Weakening','Lagging','Neutral','Unavailable','Emerging leadership','Deteriorating leadership'])
    basis=c.selectbox('Highlight basis',['Market','Sector','Factor']+(['Country'] if scope=='Global' else []))
    relevant=[x for x in edges if (not focus or x['index'] in focus)]
    candidates={x['company'] for x in relevant}
    def matches(x):
        q=x['status'];iq=nodes[x['index']]['status']
        if mode=='Emerging leadership':return q in ('Leading','Improving') and iq in ('Lagging','Weakening')
        if mode=='Deteriorating leadership':return q in ('Lagging','Weakening') and iq in ('Leading','Improving')
        return q==mode
    if mode=='All':active=candidates
    elif basis=='Market' and mode in PALETTE:active={k for k in candidates if nodes[k]['status']==mode}
    else:active={x['company'] for x in relevant if (basis=='Market' or nodes[x['index']]['kind']==basis) and matches(x)}
    ordered=sorted(candidates,key=lambda k:(k not in active,nodes[k]['name']))
    size=st.selectbox('Companies per graph page',[50,100,200],index=1);page=st.number_input('Graph page',1,max(1,(len(ordered)+size-1)//size),1)
    visible=set(ordered[(page-1)*size:page*size]);links=[x for x in edges if x['company'] in visible];visible|={x['index'] for x in links}
    fig=go.Figure();pos={}
    kinds=['Country','Sector','Company','Factor'] if scope=='Global' else ['Sector','Company','Factor']
    for i,kind in enumerate(kinds):
        group=sorted((k for k in visible if nodes[k]['kind']==kind),key=lambda k:(nodes[k]['status'],nodes[k]['name']))
        for j,k in enumerate(group):pos[k]=(i,1-(j+.5)/len(group))
    for status,color in PALETTE.items():
        for bright in (True,False):
            xs=[];ys=[]
            for x in links:
                if x['status']!=status or (x['company'] in active)!=bright:continue
                u,v=pos[x['company']],pos[x['index']];xs.extend([u[0],v[0],None]);ys.extend([u[1],v[1],None])
            if xs:fig.add_scatter(x=xs,y=ys,mode='lines',line=dict(color=color,width=1.5),opacity=.7 if bright else .12,hoverinfo='skip',showlegend=False)
    for kind,symbol in [(k,'hexagon' if k=='Factor' else 'circle') for k in kinds]:
        g=[k for k in pos if nodes[k]['kind']==kind]
        fig.add_scatter(x=[pos[k][0] for k in g],y=[pos[k][1] for k in g],mode='markers+text' if kind!='Company' or len(g)<=35 else 'markers',text=[nodes[k]['name'] for k in g],textposition='middle right',customdata=g,hovertext=[f"{nodes[k]['name']} | {nodes[k]['status']} | Return: {nodes[k]['return_pct']}%" for k in g],hoverinfo='text',name=kind,marker=dict(symbol=symbol,size=10 if kind=='Company' else 20,color=[PALETTE[nodes[k]['status']] for k in g],opacity=[1 if kind!='Company' or k in active else .2 for k in g]))
    fig.update_layout(height=760,template='plotly_dark',xaxis=dict(tickvals=list(range(len(kinds))),ticktext=kinds,range=[-.25,len(kinds)-.35]),yaxis=dict(visible=False),margin=dict(l=10,r=10,t=10,b=30),dragmode='pan',clickmode='event+select')
    st.caption(f'{len(companies)} companies calculated • {len(edges)} reported relationships • {len(active)} highlighted • {sum(nodes[k]["status"]!="Unavailable" for k in companies)} with market rotation. Graph paginated, calculations are not.')
    st.caption('Node color = market rotation; edge color = rotation relative to connected index. '+ ' | '.join(PALETTE))
    selection=st.plotly_chart(fig,use_container_width=True,on_select='rerun',selection_mode='points',key='holdings_graph')
    points=selection.selection.points;selected=points[0].get('customdata') if points else None
    keys=list(nodes);node=st.selectbox('Inspect node',keys,index=keys.index(selected) if selected in keys else 0,format_func=lambda k:nodes[k]['name'])
    st.dataframe(pd.DataFrame([nodes[node]]),hide_index=True)
    related=[dict(relationship=nodes[x['index'] if node==x['company'] else x['company']]['name'],**x) for x in edges if node in (x['company'],x['index'])]
    st.dataframe(pd.DataFrame(related).drop(columns=['company','index'],errors='ignore'),hide_index=True)
    st.subheader('Multi-entity performance comparison')
    eligible=sorted(companies,key=lambda k:nodes[k]['name'])
    connected=sorted({x['company'] for x in edges if x['index']==node},key=lambda k:nodes[k]['name'])
    sectors=sorted([k for k in indexes if nodes[k]['kind']=='Sector'],key=lambda k:nodes[k]['name'])
    factors=[k for k in indexes if nodes[k]['kind'] in ('Factor','Country')]
    left,right=st.columns(2)
    chosen=left.multiselect('Companies to compare',eligible,default=[node] if node in companies else connected[:1],format_func=lambda k:nodes[k]['name'],key='compare_companies_'+node)
    chosen_indices=right.multiselect('Countries / sectors / factors to compare',sectors+factors,default=[node] if node in indexes else [],format_func=lambda k:nodes[k]['name'],key='compare_indices_'+node)
    auto=left.checkbox('Include each company’s verified sectors',value=True)
    refs=right.multiselect('Additional comparison indices',sectors+factors,default=[node] if node in factors else [],format_func=lambda k:nodes[k]['name'],key='compare_refs_'+node)
    view=st.radio('Table view',['Excess returns','Absolute returns','All metrics'],horizontal=True)
    comparison=multi_comparison(nodes,edges,prices,indices,benchmark,end,chosen+chosen_indices,auto,refs)
    if comparison.empty:st.info('Select companies or indices to compare.')
    else:
        shown=comparison if view=='All metrics' else comparison[comparison.Metric==('Excess (pp)' if view=='Excess returns' else 'Return (%)')]
        def color(v):
            return 'color: #34D399' if v>0 else 'color: #F87171' if v<0 else ''
        styled=shown.style.format('{:+.2f}',subset=list(PERFORMANCE_PERIODS),na_rep='—').map(color,subset=list(PERFORMANCE_PERIODS))
        st.caption(f'As of {end.date()} • Returns (%) and excess (percentage points). Matched sessions per reference; additional comparisons do not imply membership. Missing history: —. Dividend treatment may differ.')
        st.dataframe(styled,use_container_width=True,hide_index=True)
        st.download_button('Download selected comparisons',comparison.to_csv(index=False).encode(),'selected-comparisons.csv')
    table=pd.DataFrame.from_dict(nodes,orient='index');st.download_button('Download all node performance',table.to_csv().encode(),'holdings-performance.csv');st.download_button('Download all relationship performance',pd.DataFrame(edges).to_csv(index=False).encode(),'holdings-relationships.csv')
