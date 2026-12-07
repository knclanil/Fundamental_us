import numpy as np
import streamlit as st
import plotly.graph_objects as go
from rotation.exposure import exposure


def _legacy_exposure_companies(links, direction, row, column):
    # Compatibility with both generations of the exposure engine.
    m = links[["ticker", "level", "group"]].dropna().drop_duplicates()
    sectors = m[m.level.eq("Sector") & ~m.group.str.contains("unclassified|conflicting|not available|ambiguous", case=False)]
    sectors = sectors[~sectors.ticker.duplicated(keep=False)]
    factors = m[m.level.eq("Factor")]
    base, other = (sectors, factors) if direction == "sector" else (factors, sectors)
    ids = set(base.ticker if row is None else base.loc[base.group.eq(row), "ticker"])
    if column is None:
        pass
    elif direction == "factor" and column == "Sector unavailable":
        ids -= set(other.ticker)
    else:
        ids &= set(other.loc[other.group.eq(column), "ticker"])
    names = links.loc[links.ticker.isin(ids), ["ticker", "name"]].copy()
    names["name"] = names.name.fillna(names.ticker).astype(str).str.strip()
    names["name"] = names.name.where(names.name.ne(""), names.ticker)
    return names.sort_values(["name", "ticker"]).drop_duplicates("ticker").reset_index(drop=True)
try:
    from rotation.exposure import exposure_companies
except ImportError:
    exposure_companies = _legacy_exposure_companies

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
    key = f'exposure-{scope}-{cat}'
    mode = st.radio('Display as', ['Percentage', 'Number of companies'], horizontal=True, key=key+'-mode')
    percent = mode == 'Percentage'
    values = pct if percent else counts
    fig=go.Figure(go.Heatmap(z=values.values,x=values.columns,y=values.index,
        customdata=np.stack([pct.values,counts.values],axis=-1),
        zmin=0,zmax=100 if percent else max(1,int(counts.values.max())),
        colorscale=[[0,'#142131'],[1,'#34D399']],colorbar=dict(title='%' if percent else 'Companies'),
        texttemplate='%{z:.1f}%' if percent else '%{z:.0f}',
        hovertemplate='%{y} / %{x}<br>%{customdata[0]:.1f}% · %{customdata[1]:.0f} companies<extra></extra>'))
    fig.update_layout(height=max(340,min(620,28*len(pct)+140)),margin=dict(l=10,r=10,t=10,b=90)); fig.update_yaxes(autorange='reversed'); st.plotly_chart(fig,use_container_width=True)
    with st.expander('Companies behind the exposure', expanded=False):
        a,b=st.columns(2)
        row=a.selectbox('Sector' if cat=='sector' else 'Factor',[None, *pct.index],format_func=lambda v: "All" if v is None else v,key=key+'-row')
        column=b.selectbox('Factor' if cat=='sector' else 'Sector',[None, *pct.columns],format_func=lambda v: "All" if v is None else v,key=key+'-column')
        companies=_legacy_exposure_companies(links,cat,row,column) if row is None or column is None else exposure_companies(links,cat,row,column)
        if row is not None and column is not None:
            st.caption(f'{len(companies)} of {totals.loc[row]} holdings · {pct.loc[row,column]:.1f}% exposure')
        else:
            st.caption(f'{len(companies)} unique holdings in the selected scope · All includes the full eligible base when the second selector is All.')
        if companies.empty:
            st.info('No observed companies in this intersection.')
        else:
            st.dataframe(companies.rename(columns={'name':'Company name','ticker':'Ticker'})[['Company name','Ticker']],height=280,use_container_width=True,hide_index=True)
            st.download_button('Download company names',companies.to_csv(index=False),f'{scope}-{cat}-companies.csv','text/csv',key=key+'-companies')
        st.download_button('Download exposure matrix',values.to_csv(),f'{scope}-{cat}-exposure.csv','text/csv',key=key+'-matrix')
