import pandas as pd
import numpy as np
from knowledge import build, derived_prices, HORIZONS

def test_consolidation():
    rows=pd.DataFrame([dict(ticker='SBIN',name='State Bank of India',isin='INE1',location='India',asset_class='Equity',sector='Financials',category='FACTOR',membership_name=x) for x in ['Nifty 50 Value 20','Nifty 500 Value 50','Nifty 200 Momentum 30']])
    exp=pd.DataFrame([dict(ticker='NIFTY50_VALUE',category='factor',label='Nifty 50 Value 20')]);n,e,m,c=build(exp,rows,'India');assert c.holdings.iloc[0]==1;assert set(n[n.node_type.eq('Factor')].node_id)=={'Factor · Value','Factor · Momentum'};assert len(m)==3;assert not n.node_type.eq('ETF').any();assert len(HORIZONS)==5
    h=m.holding_id.iloc[0];p=pd.DataFrame({h:np.arange(400)+100,'Nifty 500':np.arange(400)+200});q=derived_prices(n,e,p,'Nifty 500');assert q['Factor · Value'].notna().sum()==399
    assert n.loc[n.node_id.eq('Factor · Value'),'holding_count'].iloc[0]==1
    assert tuple(sorted(('Sector · Financials','Factor · Value'))) in set(zip(e.source_id,e.target_id))
