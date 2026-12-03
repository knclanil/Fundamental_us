from types import SimpleNamespace
import pandas as pd
from rotation.india_assets import eligibility,horizon_status,candidates,load

def test_basis():
    r=SimpleNamespace(ticker='GSEC_10Y',index_category=None,currency='INR',asset_class='GOVERNMENT_BOND',price_type='TOTAL_RETURN_INDEX')
    assert eligibility(r)==('ELIGIBLE','INR total return index')
    r.currency='USD';assert eligibility(r)[0]=='NON_INR'
    r.currency='INR';r.index_category='FACTOR';assert eligibility(r)[0]=='OTHER_ROTATION_CATEGORY'

def test_horizons():
    assert horizon_status(26)['tactical']=='INSUFFICIENT_HISTORY'
    assert horizon_status(27)['tactical']=='AVAILABLE'
    assert horizon_status(85)['intermediate']=='AVAILABLE'
    assert horizon_status(315)['strategic']=='INSUFFICIENT_HISTORY'
    assert horizon_status(316)['strategic']=='AVAILABLE'

def test_linked_and_native_query():
    class Store:
        dataset='test.dataset'
        def q(self,sql):
            assert 'p.entity_id=a.index_id' in sql and 'p.entity_id=a.code' in sql and 'LEFT JOIN prices' in sql
            return [[('NIFTY_50','Nifty 50','EQUITY','INR','PRICE_INDEX','BENCHMARK',None,None,None,None)]]
    a=load(Store());i=pd.DataFrame([('NIFTY_50','Nifty 50','BENCHMARK','2026-01-01',100),('NIFTY_NEXT_50','Next 50','BENCHMARK','2026-01-01',100)],columns=['ticker','label','category','date','price'])
    assert candidates(a,i).ticker.tolist()==['NIFTY_50','NIFTY_NEXT_50']
