import pandas as pd
from rotation.completeness import audit,expected

def test_missing_and_available():
    d=pd.DataFrame({'scope':'Global','category':'asset','ticker':'SLV','date':pd.date_range('2025-01-01',periods=400),'price':100.,'benchmark_price':100.})
    a=audit(d).set_index(['scope','category','ticker'])
    assert len(a)==len(list(expected()))
    assert a.loc[('Global','asset','SLV'),'rrg_weekly']
    assert a.loc[('Global','asset','BNDW'),'status']=='NO_PUBLISHED_PRICE'
    assert a.loc[('Global','factor','ISZE'),'status']=='DISABLED'
    assert a.loc[('USA','asset','VTI'),'published_observations']==0
