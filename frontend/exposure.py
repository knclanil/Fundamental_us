import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from rotation.exposure import exposure
from rotation.flow_dashboard import mapping


def render(reader,ref,manifest,scope,cat):
    st.subheader('Sector × Factor exposure')
    path=f'holdings/{scope.lower()}-membership.parquet'
    if path not in manifest['files']:
        st.info('Verified holdings membership snapshot unavailable for exposure analysis.'); return
    mem=reader.read(ref,manifest,path)
    if scope=='Global':
        st.info('Global exposure requires verified common economic sector and factor classifications; not yet supported.'); return
    required={'symbol','name','category','index_name'} | ({'relationship'} if scope=='USA' else set())
    if not required.issubset(mem.columns):
        st.info('Membership schema lacks required classification fields.'); return
    links=mapping(mem,scope)
    pct,totals,counts=exposure(links,cat)
    if pct.empty:
        st.info('No verified sector and factor exposure available.'); return
    st.caption('Equal-weight membership exposure, not actual portfolio weights. Current published memberships; independent of rotation date and benchmark filters.')
    st.caption('Sector rows: share of sector holdings in each factor; factors overlap and rows may exceed 100%.' if cat=='sector' else 'Factor rows: share of factor holdings in each economic sector; rows sum to 100% including unavailable classifications.')
    fig=go.Figure(go.Heatmap(z=pct.values,x=pct.columns,y=pct.index,customdata=counts.values,zmin=0,zmax=100,colorscale=[[0,'#142131'],[1,'#34D399']],colorbar=dict(title='%'),text=pct.round(1).astype(str).values,texttemplate='%{text}%',hovertemplate='%{y} / %{x}<br>%{z:.1f}% · %{customdata} holdings<extra></extra>'))
    fig.update_layout(height=max(340,min(620,28*len(pct)+140)),margin=dict(l=10,r=10,t=10,b=90)); fig.update_yaxes(autorange='reversed'); st.plotly_chart(fig,use_container_width=True)
    with st.expander('Exposure counts and denominators'):
        st.dataframe(counts.assign(**{'Total group holdings':totals}),height=300,use_container_width=True)
        st.download_button('Download exposure percentages',pct.to_csv(),f'{scope}-{cat}-exposure.csv','text/csv')
