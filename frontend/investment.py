"""Integrated research workspace, independent publication branch."""
import io,json
import pandas as pd
import streamlit as st

def render(reader):
    st.title('Investment Intelligence')
    try:
        report=json.loads(reader.get('report.json','investment-data'))
        x=pd.read_csv(io.BytesIO(reader.get('opportunities.csv','investment-data')),dtype={'company_id':str})
    except Exception:
        st.info('No investment snapshot published yet. The Investment Intelligence workflow must complete successfully.');return
    st.caption(f"As of {report['as_of']} • Annual latest-revision data, not point-in-time certified • USA peer groups use sector proxies")
    a,b,c=st.columns(3);a.metric('Companies',len(x));b.metric('Quality assessed',x.quality.notna().sum());c.metric('DCF available',x.dcf_base.notna().sum())
    a,b,c=st.columns(3);market=a.selectbox('Market',['All','USA','India']);view=b.selectbox('Research view',['Opportunity Scanner','Business Quality','Economic Moats','Industry Leaders','Intrinsic Valuation','Fundamental Lifecycle','Market Alignment','Watchlists','Monitoring','Data Coverage','Company Research','Methodology','Historical Validation']);search=c.text_input('Company / ticker / peer group')
    if market!='All':x=x[x.market==market]
    x=x[x[['company_id','ticker','name','industry']].fillna('').astype(str).apply(lambda s:s.str.contains(search,case=False,regex=False)).any(axis=1)]
    if view in ['Watchlists','Monitoring']:
        f='watchlists.csv' if view=='Watchlists' else 'events.csv';z=pd.read_csv(io.BytesIO(reader.get(f,'investment-data')),dtype={'company_id':str});z=z.merge(x[['market','company_id','ticker','name']],on=['market','company_id'],how='inner');st.dataframe(z,height=420,use_container_width=True);return
    if view=='Historical Validation':st.warning('Not certified: historical filing availability, delisted universe and corporate actions must be verified before backtesting.');return
    if view=='Methodology':st.markdown('Quality: seven peer-percentile components, all required; minimum five peers. Graham: square root of 22.5 × earnings per share × book value per share. Lynch: earnings per share × historical three-year growth in percentage points, capped at 25. DCF: five-year NOPAT forecast with growth / return on capital reinvestment. Margin of safety: 1 − price / intrinsic value. Valuations require explicit input certification. Moat candidates are quantitative only.');return
    cols={'Opportunity Scanner':['quality','moat','lifecycle','price','dcf_base','margin_of_safety','classification','coverage'],'Business Quality':['quality','roic','operating_margin','cash_conversion','interest_coverage','revenue_cagr','coverage'],'Economic Moats':['moat','quality','roic','margin_stability'],'Industry Leaders':['revenue_rank','revenue','quality'],'Intrinsic Valuation':['price','graham','lynch','dcf_bear','dcf_base','dcf_bull','margin_of_safety','reverse_dcf_growth'],'Fundamental Lifecycle':['lifecycle','revenue_growth','margin_change'],'Market Alignment':['return_3m','relative_3m','market_alignment'],'Data Coverage':['coverage','missing_inputs','period_end']}
    if view=='Company Research':
        if x.empty:st.info('No matching companies');return
        idx=st.selectbox('Company',x.index,format_func=lambda i:f"{x.loc[i,'ticker']} — {x.loc[i,'name']}");st.dataframe(x.loc[idx].rename('Value').astype(str),height=550);return
    default=['market','ticker','name','industry']+cols[view];selected=st.multiselect('Visible columns',list(x.columns),default=default);st.dataframe(x.sort_values('quality',ascending=False)[selected],height=460,use_container_width=True,hide_index=True);st.download_button('Download filtered research',x.to_csv(index=False),'research.csv')
