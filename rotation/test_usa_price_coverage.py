import pandas as pd
from .usa_price_coverage import coverage

def test_coverage():
    m=pd.DataFrame({'symbol':['A','B','unmapped:C'],'name':['A','B','C']})
    p=pd.DataFrame({'ticker':['A']*6,'date':pd.date_range('2026-11-01',periods=6),'price':[1]*6})
    x=coverage(m,p).set_index('symbol')
    assert x.loc['A','valid_5_session_endpoints']
    assert x.loc['B','status']=='NO_MATCHED_PRICE'
    assert x.loc['unmapped:C','status']=='UNMAPPED_SECURITY'
