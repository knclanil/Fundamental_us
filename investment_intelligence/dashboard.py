"""Standalone Streamlit research workspace; no changes to existing navigation."""
import streamlit as st
import pandas as pd
st.set_page_config(layout='wide',page_title='Investment Intelligence')
st.title('Investment Intelligence')
f=st.file_uploader('Opportunity snapshot',type='csv')
if f is None:st.info('Upload opportunities.csv from the investment workflow.');st.stop()
x=pd.read_csv(f);market=st.selectbox('Market',['All']+sorted(x.market.unique()));x=x if market=='All' else x[x.market==market]
search=st.text_input('Company identifier or industry');x=x[x.company_id.astype(str).str.contains(search,case=False,regex=False)|x.industry.str.contains(search,case=False,regex=False)]
a,b,c=st.columns(3);a.metric('Companies',len(x));b.metric('Quality assessed',int(x.quality.notna().sum()));c.metric('Intrinsic valuation available',int(x.dcf_base.notna().sum()))
cols=st.multiselect('Columns',list(x.columns),default=['company_id','industry','quality','moat','graham','lynch','dcf_base','margin_of_safety','market_alignment','classification','coverage']);st.dataframe(x[cols],height=420,use_container_width=True);st.download_button('Download filtered data',x.to_csv(index=False),'opportunities.csv');st.caption('Latest-revision annual financials; not point-in-time validated. Scores and DCF scenarios are research assumptions.')
