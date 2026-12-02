import pandas as pd
from star import build_star,HORIZONS

def test_star():
    exposures=pd.DataFrame([{'ticker':'IXG','category':'sector'},{'ticker':'IVLU','category':'factor'}])
    base=dict(ticker='SBIN',name='State Bank of India',location='India',exchange='NSE',asset_class='Equity',sector='Financials')
    rows=pd.DataFrame([dict(base,portfolio_id='1',fund_name='iShares Global Financials ETF'),dict(base,portfolio_id='2',fund_name='iShares International Developed Value Factor ETF'),dict(ticker='BOND',name='Bond',asset_class='Fixed Income',location='India',portfolio_id='3')])
    n,e,m,c=build_star(exposures,rows,'Global'); ids=set(n.node_id); assert set(e.source_id)|set(e.target_id)<=ids
    assert c.holdings.iloc[0]==2; assert c.matched_fund_rows.iloc[0]==2
    h=m.holding_id.iloc[0];assert h==m.holding_id.iloc[1]; assert all(tuple(sorted((h,t))) in set(zip(e.source_id,e.target_id)) for t in ['IXG','IVLU','Global universe','Country · India','Asset · Equity','Sector · Financials'])
    assert build_star(exposures,rows,'USA')[2].empty
    assert len(HORIZONS)==6
