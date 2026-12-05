import pandas as pd
import streamlit as st
from rotation.money_flow import PERIODS,screen

def render(reader,ref,manifest,scope):
    st.header(f'{scope} · Money Flow Intelligence')
    paths=[k for k in manifest['files'] if k.startswith(f'flow/{scope.lower()}-latest')]
    if not paths:
        st.info('Money flow requires a new OHLCV warehouse extraction and publication.');return
    data=pd.concat([reader.read(ref,manifest,k) for k in sorted(paths)],ignore_index=True)
    a,b,c=st.columns(3)
    anchor=a.selectbox('Anchor timeframe',list(PERIODS),index=2,key=scope+'flow_anchor')
    selected=b.multiselect('Watchlist (empty = all mapped holdings)',sorted(data.ticker.unique()),key=scope+'flow_watch')
    hide=c.checkbox('Exclude contracting volume',value=False,key=scope+'flow_hide')
    f=screen(data[data.ticker.isin(selected)] if selected else data,anchor)
    if hide:f=f[f.RVOL.ge(1)]
    currency='INR' if scope=='India' else 'USD'
    st.caption(f'As of {data.as_of.max()} · Net flow in {currency}, estimated from raw close × volume × CMF multiplier; not actual fund flows. Stale or invalid observations are unavailable. >0.15 flagged, not excluded.')
    cols=st.columns(4)
    for col,label in zip(cols,['Strong Momentum','Early Rotation','Buffered Exit','Volume flag']):
        col.metric(label if label!='Volume flag' else 'Contracting volume',int(f[label].eq(True if label!='Volume flag' else 'Contracting').sum()))
    table=f[['ticker','RVOL','Net flow']+['CMF_'+p for p in PERIODS]+['Status','Volume flag','Extended flow','last_date','sessions']].rename(columns={'Net flow':f'Net flow ({currency})','ticker':'Ticker'})
    st.dataframe(table,hide_index=True,use_container_width=True,column_config={**{'CMF_'+p:st.column_config.NumberColumn(p,format='%.3f') for p in PERIODS},'RVOL':st.column_config.NumberColumn(format='%.2f')})
    for label in ['Strong Momentum','Early Rotation','Buffered Exit']:
        st.write(label+': '+(', '.join(f.loc[f[label],'ticker']) or 'None'))
    st.download_button('Download full metrics',f.to_csv(index=False),f'{scope}-money-flow.csv','text/csv')
    st.caption('Trading-session windows: 1/5/21/63/126/189/252; YTD calendar year. Crossings require prior-session values. Thresholds supplied by user; independent backtest not performed.')
