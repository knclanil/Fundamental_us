"""Read-only correlation research over the pinned dashboard generation."""
import pandas as pd
import numpy as np
import streamlit as st
import plotly.graph_objects as go
from rotation.correlation import WINDOWS,FREQUENCIES,prices_wide,returns,window,matrix,compare,rolling,stability
from rotation.correlation_sources import load_benchmarks
from rotation.flow_dashboard import mapping
from frontend.wiki import help_topic

def render(reader,ref,manifest,scope):
    st.title('Correlation & Relationships')
    st.markdown('**Discover what moves together, what moves apart, and how closely returns match.**')
    st.caption(f'{scope} · Published price proxies · Snapshot {manifest.get("published_at","unknown")} · No new warehouse queries')
    cats=['sector','factor','asset']+(['country'] if scope=='Global' else [])+['holdings']
    kinds=st.multiselect('Compare',cats,default=['sector'],format_func=str.title,key=scope+'corr-simple-types')
    frames=[]; labels={}; sectors={}; factors={}
    for kind in kinds:
        if kind=='holdings':
            mp=f'holdings/{scope.lower()}-membership.parquet'; prefix='holdings/india-prices-' if scope=='India' else 'holdings/us-shared-prices-'
            if mp not in manifest['files']:st.warning('Holdings membership unavailable');continue
            mem=reader.read(ref,manifest,mp)
            if scope!='Global':
                links=mapping(mem,scope)
                sectors.update({"holdings:"+str(t):g for t,g in links.loc[links.level.eq("Sector"),["ticker","group"]].itertuples(index=False,name=None)})
                factors.update({"holdings:"+str(t):sorted(set(g.group)) for t,g in links[links.level.eq("Factor")].groupby("ticker")})
                for level in ['Sector','Factor']:
                    groups=sorted(links.loc[links.level.eq(level),'group'].dropna().unique())
                    selected=st.multiselect(level,groups,key=scope+'corr-simple-'+level)
                    if selected:mem=mem[mem.symbol.isin(links.loc[links.level.eq(level)&links.group.isin(selected),'ticker'])]
            names=mem[['symbol','name']].dropna(subset=['symbol']).drop_duplicates('symbol').set_index('symbol').name
            registry={str(t):str(n) for t,n in names.items()}
            parts=[reader.read(ref,manifest,path,columns=['ticker','date','price']) for path in sorted(manifest['files']) if path.startswith(prefix)]
            d=pd.concat(parts,ignore_index=True) if parts else pd.DataFrame(columns=['ticker','date','price'])
            d=d[d.ticker.isin(registry)].copy()
        else:
            d,registry=load_benchmarks(reader,ref,manifest,scope,kind)
        labels.update({kind+':'+t:f'{n} ({t}) · {kind.title()}' for t,n in registry.items()})
        if d.empty:st.warning(f'{kind.title()} price history unavailable');continue
        d=d.copy();d['ticker']=kind+':'+d.ticker.astype(str);frames.append(d)
    if not frames:st.info('Select instrument types with published history.');return
    p=prices_wide(pd.concat(frames,ignore_index=True)).reindex(columns=list(labels))
    missing=p.columns[p.notna().sum().eq(0)]
    if len(missing):st.caption(f'{len(missing):,} instruments have no published price history; retained as unavailable.')
    if p.empty:st.info('No valid price history.');return
    a,b,c=st.columns(3);period=a.selectbox('Analysis window',list(WINDOWS),index=2,format_func=lambda x: PERIOD_NAMES[x]);frequency=b.selectbox('Return frequency',list(FREQUENCIES));asof=c.date_input('As of',value=p.index.max().date(),max_value=p.index.max().date(),min_value=p.index.min().date())
    r=returns(p,frequency,pd.Timestamp(asof))
    # Use a common well-covered endpoint, never forward-fill stale observations.
    recent=r.notna().sum(axis=1).tail(10)
    if len(recent) and recent.max()>0:
        end=recent[recent>=.95*recent.max()].index[-1]
        if end<r.index[-1]:st.warning(f'Latest comparison moved to {end.date()} for common coverage; newer observations are incomplete.')
        r=r.loc[:end]
    z,n=window(r,period,frequency)
    if z.empty:st.info('No returns in selected window.');return
    st.caption(f'Effective endpoint {z.index[-1].date()} · {n} expected returns · Minimum 20 and 90% coverage · Mixed published price bases/currencies; no FX conversion. International close times may differ.')
    if 'holdings' in kinds and (holding_view:=st.radio('Holdings workspace',['Correlation groups','Minimum spanning tree','Other relationship analysis'],horizontal=True))!='Other relationship analysis':
        from frontend.correlation_tree import render_tree
        method=st.radio('Correlation method',['Pearson','Spearman'],horizontal=True).lower()
        if n<20:st.warning('Choose a window with at least 20 expected returns.');return
        holdings=[t for t in labels if t.startswith('holdings:')]
        if len(holdings)<2:st.info('Select at least two holdings.');return
        if holding_view=="Correlation groups":
            from frontend.correlation_groups import render_groups
            render_groups(z[holdings],n,method,labels,sectors,factors)
        else:render_tree(z[holdings],n,method,labels,sectors)
        return
    view=st.radio('Workspace',['Correlation matrix','Find similar instruments','Multi-period comparison','Rolling relationship'],horizontal=True,index=1 if 'holdings' in kinds else 0,key=scope+'corr-view-'+str('holdings' in kinds))
    descriptions={
        'Correlation matrix':('Which instruments move together?','Compare every selected pair. Read the color and signed number together.'),
        'Find similar instruments':('Which instruments behave most like my reference?','Look for positive correlation, beta near 1 and small return differences.'),
        'Multi-period comparison':('Does the relationship persist across time periods?','Compare short and long windows using the same endpoint.'),
        'Rolling relationship':('Is the relationship changing over time?','Follow the rolling Pearson correlation; each point uses a trailing window.')}
    question, explanation=descriptions[view]
    st.markdown(f'### {question}')
    st.caption(explanation)
    help_topic({'Correlation matrix':'22 · Correlation matrix and multi-period comparison','Multi-period comparison':'22 · Correlation matrix and multi-period comparison','Find similar instruments':'23 · Find similar instruments — regression and distance','Rolling relationship':'24 · Rolling relationship and correlation stability'}[view])
    method='pearson' if view=='Rolling relationship' else st.radio('Correlation method',['Pearson','Spearman'],horizontal=True,help='Pearson measures linear co-movement; Spearman compares return ranks.').lower()
    legend()
    opts=list(labels)
    if n<20 and view!='Multi-period comparison':
        st.warning(f'This window has only {n} expected observations. Choose a longer window or more frequent returns (minimum 20).');return
    if view=='Correlation matrix':
        chosen=st.multiselect('Matrix instruments (maximum 100)',opts,default=opts[:min(100,len(opts))] if 'holdings' not in kinds else opts[:min(12,len(opts))],format_func=labels.get,max_selections=100)
        if len(chosen)<2:st.info('Choose at least two instruments.');return
        m=matrix(z[chosen],n,method)
        pairs=m.where(np.triu(np.ones(m.shape,dtype=bool),1)).stack()
        a,b,c=st.columns(3);a.metric('Available pairs',f'{len(pairs):,} / {len(chosen)*(len(chosen)-1)//2:,}');b.metric('Strong positive pairs',int((pairs>=.6).sum()));c.metric('Strong inverse pairs',int((pairs<=-.6).sum()))
        full=m.rename(index=labels,columns=labels)
        if len(chosen)<=25:
            short=[t.split(':',1)[1]+' · '+t.split(':',1)[0] for t in chosen]
            heatmap(m,short,short,[labels[t] for t in chosen],[labels[t] for t in chosen])
        else:st.info('For readability, the heatmap is shown for up to 25 instruments. The full numeric matrix is below.')
        if len(chosen)>25 or st.toggle('Show numerical matrix',value=False):
            st.dataframe(styled(full,list(full.columns)),height=420,use_container_width=True)
        st.download_button('Download matrix (CSV)',full.to_csv(),'correlation-matrix.csv');return
    anchor=st.selectbox('Reference instrument',opts,format_func=labels.get)
    targets=[t for t in opts if t!=anchor]
    if not targets:st.info('Select another instrument type or instrument.');return
    if view=='Rolling relationship':
        target=st.selectbox('Comparison instrument',targets,format_func=labels.get);series=rolling(r,anchor,target,n)
        stats=stability(series);valid=series.dropna()
        if valid.empty:st.warning('No eligible rolling observations.');return
        a,b,c=st.columns(3);a.metric('Latest available correlation',signed(valid.iloc[-1]));b.metric('Average correlation',signed(stats.get('Mean correlation')));c.metric('Correlation variability',number(stats.get('Correlation volatility')))
        st.caption(f'Latest available rolling observation: {valid.index[-1].date()}. Lower variability means a more stable relationship.')
        fig=go.Figure(go.Scatter(x=series.index,y=series,mode='lines',line=dict(color='#318b91',width=2),connectgaps=False,hovertemplate='%{x|%d %b %Y}<br>Correlation %{y:+.2f}<extra></extra>'))
        for lo,hi,color in [(-1,-.6,'#f4d5cf'),(.6,1,'#cce9e3')]:fig.add_hrect(y0=lo,y1=hi,fillcolor=color,opacity=.35,line_width=0)
        fig.add_hline(y=0,line_dash='dash',line_color='#8795a5');fig.update_layout(height=370,yaxis=dict(range=[-1,1],title='Pearson correlation'),margin=dict(l=10,r=10,t=10,b=10));st.plotly_chart(fig,use_container_width=True)
        st.dataframe(pd.DataFrame([{'Metric':k,'Value':f'{v:.1f}%' if k.endswith('(%)') else str(v) if k in ['Rolling observations','Sign reversals'] else signed(v) if k=='Change first to last' else number(v)} for k,v in stats.items()]),hide_index=True,use_container_width=True)
        if len(valid)<20:st.info('At least 20 rolling observations are required for stability statistics.')
        st.download_button('Download rolling history (CSV)',series.to_csv(),'rolling-correlation.csv');return
    if view=='Multi-period comparison':
        chosen=st.multiselect('Comparison instruments',targets,default=targets if len(targets)<=100 else targets[:10],format_func=labels.get)
        if not chosen:return
        table=pd.DataFrame({w:compare(*_args(r[[anchor]+chosen],anchor,w,frequency),frequency)[method.title()] for w in WINDOWS}).rename(index=labels,columns=PERIOD_NAMES)
        st.caption('Blank cells indicate insufficient data, a stale endpoint or undefined correlation. The analysis-window selector does not restrict this all-period view.')
        st.dataframe(styled(table,list(table.columns)),height=440,use_container_width=True)
    else:
        table=compare(z,anchor,n,frequency).rename(index=labels)
        table.insert(0,'Relationship',table[method.title()].map(relationship))
        a,b,c=st.columns(3);a.metric('Eligible comparisons',f"{table.Status.eq('Available').sum():,} / {len(table):,}");b.metric('Strong positive',int((table[method.title()]>=.6).sum()));c.metric('Strong inverse',int((table[method.title()]<=-.6).sum()))
        a,b=st.columns(2);direction=a.selectbox('Relationship filter',['All','Positive','Inverse','Near zero','Unavailable']);sort=b.selectbox('Sort by',[method.title(),'Tracking error (%)','Return distance (%)','Residual volatility (%)'])
        x=table[method.title()]; masks={'Positive':x>=.2,'Inverse':x<=-.2,'Near zero':x.abs()<.2,'Unavailable':x.isna()}
        shown=table if direction=='All' else table[masks[direction]]
        shown=shown.sort_values(sort,ascending=sort.endswith('(%)') or (direction=='Inverse' and sort==method.title()),na_position='last')
        detail=st.toggle('Show regression and data coverage details',value=False)
        cols=['Relationship',method.title(),'Beta','Tracking error (%)','Return distance (%)','Status']
        if detail:cols=list(table.columns)
        st.caption('Beta near 1 means similar sensitivity. Lower tracking error and return distance mean closer returns; neither alone guarantees positive co-movement.')
        st.dataframe(styled(shown[cols],[k for k in ['Pearson','Spearman'] if k in cols]),height=460,use_container_width=True)
        st.caption(f'Showing {len(shown):,} of {len(table):,} comparisons. CSV includes all metrics and comparisons.')
    st.download_button('Download all results (CSV)',table.to_csv(),'relationships.csv')
    with st.expander('Data and interpretation notes'):
        st.write('Aligned simple returns, not price levels. Beta regresses comparison returns on reference returns. Tracking error and residual volatility are annualized; return distance and alpha are per return period. Current memberships are not point-in-time. No causal or predictive inference. Missing or conflicting prices are not filled. Weekly/monthly use shared bucket endpoints and omit unfinished buckets. Global holdings use published US-listed portfolio coverage only.')

PERIOD_NAMES={'1M':'1 month','3M':'3 months','6M':'6 months','9M':'9 months','1Y':'1 year','2Y':'2 years','3Y':'3 years','5Y':'5 years'}

def signed(v):return '—' if pd.isna(v) else f'{v:+.2f}'
def number(v):return '—' if pd.isna(v) else f'{v:.2f}'
def relationship(v):
    if pd.isna(v):return 'Unavailable'
    if abs(v)<.2:return 'Near zero'
    strength='Very strong' if abs(v)>=.8 else 'Strong' if abs(v)>=.6 else 'Moderate' if abs(v)>=.4 else 'Weak'
    return strength+(' positive' if v>0 else ' inverse')

def cell(v):
    if pd.isna(v):return 'background-color:#e2e8f0;color:#475569'
    if abs(v)<.2:return 'background-color:#f1f5f9;color:#334155'
    colors=('#b9e4d9','#83c9ba','#398e82','#17665e') if v>0 else ('#f5d9d2','#e9afa2','#c77b70','#984a43')
    i=min(3,int((abs(v)+1e-9)/.2)-1)
    return f'background-color:{colors[i]};color:{"#ffffff" if i>=2 else "#172b35"}'

def styled(df,corr):
    fmt={k:signed for k in corr}
    fmt.update({k:'{:.1f}%' for k in df if k.endswith('(%)')})
    if 'Alpha per period (%)' in df:fmt['Alpha per period (%)']='{:+.3f}%'
    if 'Return distance (%)' in df:fmt['Return distance (%)']='{:.2f}%'
    for k in ['Beta','R squared']: 
        if k in df:fmt[k]='{:.2f}'
    style=df.style.format(fmt,na_rep='—')
    return style.map(cell,subset=corr) if hasattr(style,'map') else style.applymap(cell,subset=corr)

def legend():
    st.markdown('**Reading the colors:** 🟢 Positive = moves together · 🔴 Inverse = moves apart · Gray = near zero · — = unavailable')
    st.caption('Magnitude: 0.00–0.19 near zero | 0.20–0.39 weak | 0.40–0.59 moderate | 0.60–0.79 strong | 0.80–1.00 very strong. Color indicates direction, not investment quality.')

def heatmap(m,x,y,fullx,fully):
    text=m.apply(lambda col:col.map(signed)).values
    custom=np.empty((*m.shape,2),dtype=object);custom[:,:,0]=np.broadcast_to(fullx,m.shape);custom[:,:,1]=np.broadcast_to(np.array(fully)[:,None],m.shape)
    fig=go.Figure(go.Heatmap(z=m.values,x=x,y=y,text=text,texttemplate='%{text}',customdata=custom,zmin=-1,zmax=1,colorscale=[[0,'#984a43'],[.2,'#c77b70'],[.4,'#f5d9d2'],[.5,'#f1f5f9'],[.6,'#b9e4d9'],[.8,'#398e82'],[1,'#17665e']],hoverongaps=False,hovertemplate='%{customdata[1]}<br>%{customdata[0]}<br>Correlation: %{z:+.2f}<extra></extra>',colorbar=dict(tickvals=[-1,-.5,0,.5,1],ticktext=['−1.00','−0.50','0.00','+0.50','+1.00'])))
    fig.update_layout(height=max(380, min(850, 160+29*len(y))),margin=dict(l=10,r=10,t=10,b=10),plot_bgcolor='#e2e8f0');fig.update_yaxes(autorange='reversed');fig.update_xaxes(tickangle=-45);st.plotly_chart(fig,use_container_width=True)

def _args(r,anchor,w,f):
    z,n=window(r,w,f);return z,anchor,n
