"""Read-only correlation research over the pinned dashboard generation."""
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from rotation.correlation import WINDOWS,FREQUENCIES,prices_wide,returns,window,matrix,compare,rolling,stability
from rotation.dashboard_model import universe
from rotation.flow_dashboard import mapping

def render(reader,ref,manifest,scope):
    st.title('Correlation & Relationship Intelligence')
    st.caption(f'{scope} · Published price proxies · Snapshot {manifest.get("published_at","unknown")} · No new warehouse queries')
    cats=['asset','sector','factor']+(['country'] if scope=='Global' else [])+['holdings']
    kinds=st.multiselect('Instrument types',cats,default=['asset','sector','factor'],key=scope+'corr-types')
    frames=[]; labels={}
    for kind in kinds:
        if kind=='holdings':
            mp=f'holdings/{scope.lower()}-membership.parquet'; prefix='holdings/india-prices-' if scope=='India' else 'holdings/us-shared-prices-'
            if mp not in manifest['files']:st.warning('Holdings membership unavailable');continue
            mem=reader.read(ref,manifest,mp)
            if scope!='Global':
                links=mapping(mem,scope)
                for level in ['Sector','Factor','Industry']:
                    groups=sorted(links.loc[links.level.eq(level),'group'].dropna().unique())
                    selected=st.multiselect('Holding '+level+' filter',groups,key=scope+'corr-'+level)
                    if selected:mem=mem[mem.symbol.isin(links.loc[links.level.eq(level)&links.group.isin(selected),'ticker'])]
            names=mem[['symbol','name']].dropna(subset=['symbol']).drop_duplicates('symbol').set_index('symbol').name
            registry={str(t):str(n) for t,n in names.items()}
        else:
            prefix=f'{scope}/{kind}/daily-';registry=universe(scope,kind)
        paths=sorted(p for p in manifest['files'] if p.startswith(prefix))
        labels.update({kind+':'+t:f'{n} ({t}) · {kind.title()}' for t,n in registry.items()})
        if not paths:st.warning(f'{kind.title()} price history unavailable');continue
        for path in paths:
            d=reader.read(ref,manifest,path,columns=['ticker','date','price']);d=d[d.ticker.isin(registry)].copy();d['ticker']=kind+':'+d.ticker.astype(str);frames.append(d)
    if not frames:st.info('Select instrument types with published history.');return
    p=prices_wide(pd.concat(frames,ignore_index=True)).reindex(columns=list(labels))
    if p.empty:st.info('No valid price history.');return
    a,b,c=st.columns(3);period=a.selectbox('Analysis window',list(WINDOWS),index=2);frequency=b.selectbox('Return frequency',list(FREQUENCIES));asof=c.date_input('As of',value=p.index.max().date(),max_value=p.index.max().date(),min_value=p.index.min().date())
    r=returns(p,frequency,pd.Timestamp(asof));z,n=window(r,period,frequency)
    if z.empty:st.info('No returns in selected window.');return
    st.caption(f'Effective endpoint {z.index[-1].date()} · {n} expected returns · Minimum 20 and 90% coverage · Mixed published price bases/currencies; no FX conversion. International close times may differ.')
    view=st.radio('Workspace',['Correlation matrix','Find similar instruments','Multi-period comparison','Rolling relationship'],horizontal=True)
    method=st.radio('Correlation method',['Pearson','Spearman'],horizontal=True).lower()
    opts=list(labels)
    if view=='Correlation matrix':
        chosen=st.multiselect('Matrix instruments (maximum 100)',opts,default=opts[:min(20,len(opts))],format_func=labels.get,max_selections=100)
        if len(chosen)<2:return
        m=matrix(z[chosen],n,method).rename(index=labels,columns=labels)
        fig=go.Figure(go.Heatmap(z=m.values,x=m.columns,y=m.index,zmin=-1,zmax=1,colorscale=[[0,'#b85c65'],[.5,'#e5e7eb'],[1,'#267e80']],hoverongaps=False));fig.update_layout(height=550,margin=dict(l=10,r=10,t=10,b=10));fig.update_yaxes(autorange='reversed');st.plotly_chart(fig,use_container_width=True)
        st.dataframe(m.round(3),height=350);st.download_button('Download matrix',m.to_csv(),'correlation-matrix.csv');return
    anchor=st.selectbox('Reference instrument',opts,format_func=labels.get)
    targets=[t for t in opts if t!=anchor]
    if not targets:return
    if view=='Rolling relationship':
        target=st.selectbox('Comparison instrument',targets,format_func=labels.get);series=rolling(r,anchor,target,n)
        st.line_chart(series.rename('Pearson correlation'));st.dataframe(pd.DataFrame([stability(series)]),hide_index=True);st.download_button('Download rolling history',series.to_csv(),'rolling-correlation.csv');return
    if view=='Multi-period comparison':
        chosen=st.multiselect('Comparison instruments',targets,default=targets[:min(10,len(targets))],format_func=labels.get)
        if not chosen:return
        table=pd.DataFrame({w:compare(*_args(r[[anchor]+chosen],anchor,w,frequency),frequency)[method.title()] for w in WINDOWS})
    else:
        table=compare(z,anchor,n,frequency)
        sort=st.selectbox('Sort by',['Pearson','Spearman','Tracking error (%)','Return distance (%)','Residual volatility (%)']);table=table.sort_values(sort,ascending=sort.endswith('(%)'),na_position='last')
    table=table.rename(index=labels);st.dataframe(table.round(3),height=450);st.download_button('Download all results',table.to_csv(),'relationships.csv')
    with st.expander('Methodology and limitations'):
        st.write('Correlation uses aligned simple returns, not price levels. Beta regresses comparison returns on reference returns. Tracking error is annualized standard deviation of return differences; distance is per-period root mean squared difference. Rolling stability uses available rolling Pearson observations, which overlap. Current holdings membership is not point-in-time. No causal or predictive inference. Missing or conflicting prices are not filled. Weekly/monthly use shared bucket endpoints and omit unfinished buckets. Global holdings use published US-listed portfolio coverage only.')

def _args(r,anchor,w,f):
    z,n=window(r,w,f);return z,anchor,n
