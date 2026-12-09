import pandas as pd
import streamlit as st

GROUPS = {
 'Revenue quality': {'revenue_growth':'Revenue growth','revenue_cagr':'Three-year revenue growth','revenue_consistency':'Revenue consistency','revenue_cyclicality':'Revenue cyclicality'},
 'Earnings quality': {'eps_cagr':'Three-year earnings per share growth','cash_conversion':'Operating cash flow / net income','accrual_ratio':'Accrual ratio'},
 'Profitability': {'gross_margin':'Gross profit margin','operating_margin':'Operating profit margin','net_margin':'Net profit margin'},
 'Capital efficiency': {'roic':'Return on invested capital (proxy)','roce':'Return on capital employed','roe':'Return on equity','roa':'Return on assets'},
 'Cash generation': {'fcf':'Free cash flow','fcf_margin':'Free cash flow margin','fcf_consistency':'Free cash flow consistency'},
 'Financial strength': {'debt':'Total debt','debt_assets':'Debt / assets','current_ratio':'Current ratio','interest_coverage':'Interest coverage'},
 'Capital allocation': {'reinvestment':'Reinvestment rate','dividends':'Reported cash dividends','buybacks':'Share repurchases','share_growth':'Inverse share count growth (three-year)'},
 'Business stability': {'earnings_volatility':'Earnings volatility','margin_stability':'Negative margin standard deviation'},
 'Growth sustainability': {'sustainable_growth':'Sustainable growth rate','incremental_roic':'Incremental return on invested capital'},
 'Financial improvement': {'growth_acceleration':'Revenue growth acceleration','margin_change':'Operating margin change'},
}
LABELS={k:v for g in GROUPS.values() for k,v in g.items()}
LABELS.update(market='Market',ticker='Ticker',name='Company',industry='Peer group',quality='Business quality score',coverage='Weighted score coverage',price='Price (local currency)',period_end='Financial period end',moat='Moat evidence',lifecycle='Fundamental lifecycle',classification='Research classification',margin_of_safety='Margin of safety',dcf_base='Base intrinsic value',graham='Graham Number',lynch='Peter Lynch value',dcf_bear='Bear intrinsic value',dcf_bull='Bull intrinsic value',reverse_dcf_growth='Implied growth',return_3m='Three-month return',relative_3m='Three-month relative return',revenue_rank='Peer revenue rank',revenue='Revenue',market_alignment='Market alignment',missing_inputs='Missing financial inputs')
PERCENT={'revenue_growth','revenue_cagr','eps_cagr','accrual_ratio','gross_margin','operating_margin','net_margin','roic','roce','roe','roa','fcf_margin','debt_assets','share_growth','margin_stability','sustainable_growth','incremental_roic','margin_change','growth_acceleration','margin_of_safety','reverse_dcf_growth','return_3m','relative_3m','reinvestment'}
IDENTITY=['market','ticker','name','industry']
def coverage_table(x, keys):
 return pd.DataFrame([{'Metric':LABELS.get(k,k),'Available':int(x[k].notna().sum()) if k in x else 0,'Missing':int(x[k].isna().sum()) if k in x else len(x),'Coverage (%)':round(100*x[k].notna().mean(),1) if k in x and len(x) else None,'Status':'Published' if k in x else 'Not implemented in snapshot'} for k in keys])
def render_table(x,view,defaults):
 with st.expander('Filters and financial dimensions',expanded=True):
  a,b=st.columns(2)
  for col,label,box in [('industry','Peer groups',a),('classification','Research classifications',b),('lifecycle','Fundamental lifecycle',a),('moat','Moat evidence',b)]:
   if col in x:
    choices=box.multiselect(label,sorted(x[col].dropna().unique()),key='iv_'+col)
    if choices:x=x[x[col].isin(choices)]
  groups=st.multiselect('Financial dimensions',list(GROUPS),default=['Profitability','Capital efficiency'] if view=='Business Quality' else [],key='iv_dimensions_'+view)
  requested=list(dict.fromkeys(k for g in groups for k in GROUPS[g]))
  options=list(dict.fromkeys([k for k in defaults+requested if k not in IDENTITY]+[k for k in LABELS if k in x and k not in IDENTITY]))
  selected=st.multiselect('Financial metrics and research columns',options,default=list(dict.fromkeys([k for k in defaults+requested if k not in IDENTITY])),format_func=lambda k:LABELS.get(k,k),key='iv_metrics_'+view)
  mode=st.radio('Data availability',['All companies','At least one selected metric available','All selected metrics available'],horizontal=True,key='iv_avail_'+view)
  hide=st.checkbox('Hide columns with no available values',True,key='iv_hide_'+view)
 keys=list(dict.fromkeys(selected)); cov=coverage_table(x,keys)
 with st.expander('Selected metric coverage and missing data'):
  st.dataframe(cov,hide_index=True,use_container_width=True,height=300)
  st.caption('Missing values are not zero. Unimplemented metrics are not calculated by this dashboard. Weighted quality coverage is not the same as selected metric coverage.')
 present=[k for k in keys if k in x and x[k].notna().any()]
 if mode!='All companies':
  checks=x.reindex(columns=keys).notna()
  x=x[checks.any(axis=1) if mode.startswith('At least') else checks.all(axis=1)] if keys else x
 cols=[k for k in IDENTITY if k in x]+(present if hide else keys)
 st.caption(f'{len(x):,} companies • {len(present)} of {len(keys)} selected columns contain data before availability filtering • Financial amounts in local currency (USA: USD; India: INR).')
 z=x.reindex(columns=cols).copy(); config={}
 for k in cols:
  label=LABELS.get(k,k.replace('_',' ').title())
  if k in PERCENT:
   z[k]=pd.to_numeric(z[k],errors='coerce')*100;config[k]=st.column_config.NumberColumn(label,format='%.2f%%')
  elif k in ['quality','coverage']:config[k]=st.column_config.NumberColumn(label,format='%.1f')
  elif k in ['fcf','debt','dividends','revenue']:
   z[k]=pd.to_numeric(z[k],errors='coerce')/1e6;config[k]=st.column_config.NumberColumn(label+' (local millions)',format='%.2f')
  elif pd.api.types.is_numeric_dtype(z[k]):config[k]=st.column_config.NumberColumn(label,format='%.2f')
  else:config[k]=st.column_config.Column(label)
 st.dataframe(z,column_config=config,height=460,use_container_width=True,hide_index=True)
 st.download_button('Download filtered research (raw units)',x.reindex(columns=cols).to_csv(index=False),'research.csv',key='iv_download_'+view)
