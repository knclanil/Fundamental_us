import numpy as np
import streamlit as st
import plotly.graph_objects as go
from rotation.exposure import exposure

def _local_memberships(links, direction):
    m=links[['ticker','level','group']].dropna().drop_duplicates()
    s=m[m.level.eq('Sector') & ~m.group.str.contains('unclassified|conflicting|not available|ambiguous',case=False)]
    s=s[~s.ticker.duplicated(keep=False)]
    f=m[m.level.eq('Factor')]
    base,other=(s,f) if direction=='sector' else (f,s)
    return base, other


def _local_exposure_with_totals(links, direction):
    """Margins count unique covered securities, not overlapping memberships."""
    pct, denominators, counts = exposure(links, direction)
    base, other = _local_memberships(links, direction)
    universe = set(base.ticker)
    covered = universe & set(other.ticker) if direction == 'sector' else universe
    label = 'Total (unique)'
    counts = counts.copy()
    pct = pct.copy()
    for row in counts.index:
        n = len(set(base.loc[base.group.eq(row), 'ticker']) & covered)
        counts.loc[row, label] = n
        pct.loc[row, label] = 100 * n / len(covered) if covered else 0
    for col in counts.columns:
        ids = (covered if col == label else universe - set(other.ticker)
               if direction == 'factor' and col == 'Sector unavailable'
               else universe & set(other.loc[other.group.eq(col), 'ticker']))
        counts.loc[label, col] = len(ids)
        pct.loc[label, col] = 100 * len(ids) / len(covered) if covered else 0
    # Sort both axes by distinct-company totals, with alphabetical tie breaks.
    rows = sorted((r for r in counts.index if r != label),
                  key=lambda r: (-counts.loc[r, label], str(r).casefold(), str(r))) + [label]
    cols = sorted((c for c in counts.columns if c != label),
                  key=lambda c: (-counts.loc[label, c], str(c).casefold(), str(c))) + [label]
    return pct.loc[rows, cols], counts.loc[rows, cols].astype(int)




def _legacy_exposure_companies(links, direction, row, column):
    # Compatibility with both generations of the exposure engine.
    m = links[["ticker", "level", "group"]].dropna().drop_duplicates()
    sectors = m[m.level.eq("Sector") & ~m.group.str.contains("unclassified|conflicting|not available|ambiguous", case=False)]
    sectors = sectors[~sectors.ticker.duplicated(keep=False)]
    factors = m[m.level.eq("Factor")]
    base, other = (sectors, factors) if direction == "sector" else (factors, sectors)
    def selected(frame, groups):
        if groups is None:
            return set(frame.ticker)
        groups = [groups] if isinstance(groups, str) else list(groups)
        return set(frame.ticker if not groups else frame.loc[frame.group.isin(groups), 'ticker'])

    ids = selected(base, row)
    columns = [column] if isinstance(column, str) else list(column or [])
    if columns:
        matches = selected(other, columns)
        if direction == 'factor' and 'Sector unavailable' in columns:
            matches |= set(base.ticker) - set(other.ticker)
        ids &= matches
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
    st.subheader('Sector × Factor exposure' if cat=='sector' else 'Factor × Sector exposure')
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
    display_pct, display_counts = _local_exposure_with_totals(links, cat)
    values = display_pct if percent else display_counts
    st.caption('Totals: share of all unique companies represented in the exposure matrix. Right: row share. Bottom: column share. Grand total: 100%. Overlapping factor shares may exceed 100% when added. Both axes are sorted by unique totals, largest first.')
    body = values.copy().astype(float)
    body.iloc[-1, :] = np.nan
    body.iloc[:, -1] = np.nan
    margins = values.copy().astype(float)
    margins.iloc[:-1, :-1] = np.nan
    # Explicitly mask labels as well as z: Plotly can render text on missing cells.
    def labels(frame):
        return [[('' if not np.isfinite(v) else f'{v:.2f}%' if percent else f'{v:.0f}')
                 for v in row] for row in frame.to_numpy()]
    fig=go.Figure(go.Heatmap(z=body.values,x=values.columns,y=values.index,
        customdata=np.stack([display_pct.values,display_counts.values],axis=-1),
        zmin=0,zmax=100 if percent else max(1,int(counts.values.max())),
        colorscale=[[0,'#142131'],[1,'#34D399']],colorbar=dict(title='%' if percent else 'Companies'),
        text=labels(body),texttemplate='%{text}',textfont=dict(size=11),hoverongaps=False,
        hovertemplate='%{y} / %{x}<br>%{customdata[0]:.2f}% · %{customdata[1]:.0f} companies<extra></extra>'))
    fig.add_trace(go.Heatmap(z=margins.values,x=values.columns,y=values.index,
        customdata=np.stack([display_pct.values,display_counts.values],axis=-1),
        colorscale=[[0,'#334155'],[1,'#334155']],showscale=False,
        text=labels(margins),texttemplate='%{text}',textfont=dict(size=11),hoverongaps=False,
        hovertemplate='%{y} / %{x}<br>%{customdata[0]:.2f}% · %{customdata[1]:.0f} unique companies<extra></extra>'))
    fig.update_layout(height=max(340,min(620,28*len(values)+140)),margin=dict(l=10,r=10,t=10,b=90)); fig.update_yaxes(autorange='reversed',categoryorder='array',categoryarray=list(values.index)); fig.update_xaxes(tickangle=-40,automargin=True,categoryorder='array',categoryarray=list(values.columns)); st.plotly_chart(fig,use_container_width=True,config={'displayModeBar':False})
    with st.expander('Companies behind the exposure', expanded=False):
        a,b=st.columns(2)
        rows=a.multiselect('Sectors' if cat=='sector' else 'Factors',list(display_counts.index[:-1]),placeholder='All — select to narrow',key=key+'-rows-multi')
        columns=b.multiselect('Factors' if cat=='sector' else 'Sectors',list(display_counts.columns[:-1]),placeholder='All — select to narrow',key=key+'-columns-multi')
        st.caption('Empty selection = All. Match any selected group within each selector, and both selectors together.')
        companies=_legacy_exposure_companies(links,cat,rows,columns)
        if len(rows)==1 and len(columns)==1:
            st.caption(f'{len(companies)} of {totals.loc[rows[0]]} holdings · {pct.loc[rows[0],columns[0]]:.1f}% exposure')
        else:
            st.caption(f'{len(companies)} unique holdings in the selected scope')
        if companies.empty:
            st.info('No observed companies in this intersection.')
        else:
            view=st.radio('Company workspace', ['Leadership analysis','Membership list'], horizontal=True, key=key+'-company-view')
            if view=='Membership list':
                st.dataframe(companies.rename(columns={'name':'Company name','ticker':'Ticker'})[['Company name','Ticker']],height=280,use_container_width=True,hide_index=True)
                st.download_button('Download company names',companies.to_csv(index=False),f'{scope}-{cat}-companies.csv','text/csv',key=key+'-companies')
            else:
                from frontend.exposure_leadership import render as render_leadership
                render_leadership(reader,ref,manifest,scope,cat,links,companies,rows,columns,key)
        st.download_button('Download exposure matrix',values.to_csv(),f'{scope}-{cat}-exposure.csv','text/csv',key=key+'-matrix')
