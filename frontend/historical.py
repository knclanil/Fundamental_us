"""All holdings, exact reported dates, multi-metric comparison."""
import io
import pandas as pd
import streamlit as st
from frontend.investment_table import GROUPS,LABELS,PERCENT

def render(reader,market):
    st.caption('Current holdings applied retrospectively • latest-revision financials • exact period ends, not synchronized fiscal quarters. Quarterly cash flow and annualized capital returns are suppressed until certified.')
    markets=['USA','India'] if market=='All' else [market]
    def failure(path, branch, exc):
        status=getattr(getattr(exc,'response',None),'status_code',None)
        reason={404:'File or branch not found, or token lacks access',403:'Access denied or API rate limit',401:'Invalid or expired token'}.get(status,type(exc).__name__)
        st.warning(f'{branch}/{path}: {reason}'+(f' (HTTP {status})' if status else ''))
    try:
        ref,manifest=reader.manifest()
    except Exception as e:
        failure('manifest.json','dashboard-data',e);return
    try:
        ids=pd.read_csv(io.BytesIO(reader.get('history-identities.csv','investment-data')),dtype={'company_id':str})
    except Exception as e:
        failure('history-identities.csv','investment-data',e);return
    mappings=[]; histories=[]
    for m in markets:
        path=f'flow/{m.lower()}-mapping.parquet'
        try:
            mapping=reader.read(ref,manifest,path).assign(market=m)
        except Exception as e:
            failure(path,'dashboard-data',e);continue
        path=f'history-{m}.parquet'
        try:
            history=pd.read_parquet(io.BytesIO(reader.get(path,'investment-data')))
        except Exception as e:
            failure(path,'investment-data',e);continue
        mappings.append(mapping);histories.append(history)
    if not mappings:
        st.info('No market has both historical financial data and holdings mapping. Check the Investment Intelligence and Global and India Market Acquisition workflows.');return
    links=pd.concat(mappings,ignore_index=True);hist=pd.concat(histories,ignore_index=True)
    links=links[links.level.isin(['Sector','Factor','Sectoral Index'])]; a,b=st.columns(2)
    sectors=a.multiselect('Sectors',sorted(links.loc[links.level.eq('Sector'),'group'].unique())); factors=b.multiselect('Factors',sorted(links.loc[links.level.eq('Factor'),'group'].unique())); match=b.checkbox('Match all selected factors')
    universe=links[['market','ticker','name']].drop_duplicates(['market','ticker'])
    for level,choices in [('Sector',sectors),('Factor',factors)]:
        if choices:
            z=links[links.level.eq(level)&links.group.isin(choices)]; counts=z.groupby(['market','ticker']).group.nunique(); keep=counts[counts.ge(len(choices) if level=='Factor' and match else 1)].reset_index()[['market','ticker']];universe=universe.merge(keep,on=['market','ticker'])
    ids=ids.dropna(subset=['ticker']).drop_duplicates(['market','ticker','company_id']);ids=ids[~ids.duplicated(['market','ticker'],False)]
    universe=universe.merge(ids[['market','ticker','company_id']],how='left',on=['market','ticker']);st.metric('Underlying holdings',len(universe));st.caption(f'{universe.company_id.notna().sum()} mapped to financial identities; unmapped holdings retained.')
    hist.company_id=hist.company_id.astype(str);hist.period_end=pd.to_datetime(hist.period_end).dt.strftime('%Y-%m-%d');hist=hist.merge(universe.dropna(subset=['company_id']),on=['market','company_id'],how='inner')
    dims=st.multiselect('Financial dimensions',list(GROUPS),default=['Profitability','Capital efficiency']); opts=list(dict.fromkeys(k for d in dims for k in GROUPS[d])); metrics=st.multiselect('Metrics',opts,default=opts,format_func=lambda k:LABELS.get(k,k)); freq=st.multiselect('Reporting frequency',['quarterly','annual','ttm','half-yearly'],default=['quarterly','annual']); mode=st.selectbox('Analysis',['Actual values','Peer rank','Peer percentile','Relative to peer median','Consistency']);
    if not metrics:return
    for f in freq:
        st.subheader(f.title());z=hist[hist.frequency.eq(f)];periods=sorted(z.period_end.unique(),reverse=True)
        if not periods:st.info('No published observations for this frequency.');continue
        base=universe.set_index(['market','ticker','name']).index
        for k in metrics:
            st.markdown('**'+LABELS.get(k,k)+'**'); v=z.reindex(columns=['market','ticker','name','period_end',k]);v[k]=pd.to_numeric(v[k],errors='coerce'); w=v.pivot(index=['market','ticker','name'],columns='period_end',values=k).reindex(index=base,columns=periods); coverage=w.notna().sum(axis=1);st.caption(f'{int(coverage.gt(0).sum())}/{len(w)} holdings with observations; {int(w.notna().sum().sum())}/{w.size} cells available.')
            if mode=='Peer rank':w=w.groupby(level='market').rank(ascending=k in ['debt_assets','earnings_volatility','margin_stability'],method='min')
            elif mode=='Peer percentile':w=w.groupby(level='market').rank(ascending=k not in ['debt_assets','earnings_volatility','margin_stability'],pct=True)*100
            elif mode=='Relative to peer median':w=w-w.groupby(level='market').transform('median')
            elif mode=='Consistency':w=pd.DataFrame({'Average':w.mean(axis=1),'Median':w.median(axis=1),'Minimum':w.min(axis=1),'Maximum':w.max(axis=1),'Standard deviation':w.std(axis=1),'Observations':coverage})
            if k in ['fcf','debt','dividends','revenue'] and mode not in ['Peer rank','Peer percentile']:
                w=w/1e6 if mode!='Consistency' else w.assign(**{c:w[c]/1e6 for c in w if c!='Observations'});st.caption('Local currency millions (USD / INR); ranks and medians within each market.')
            if k in PERCENT and mode not in ['Peer rank','Peer percentile']:w=w*100 if mode!='Consistency' else w.assign(**{c:w[c]*100 for c in w if c!='Observations'})
            st.dataframe(w.reset_index(),column_config={'market':st.column_config.Column('Market',pinned=True),'ticker':st.column_config.Column('Ticker',pinned=True),'name':st.column_config.Column('Company',pinned=True)},height=320,use_container_width=True,hide_index=True);st.download_button('Download '+LABELS.get(k,k),w.to_csv(),f'{f}-{k}.csv',key=f'hist-{f}-{k}')
