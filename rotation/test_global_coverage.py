import pandas as pd
import numpy as np
from rotation.coverage import quilt_rows,shared_global_prices,rotation_status
from rotation.dashboard_model import universe
from rotation.asset_registry import group
from global_core.market_registry import GLOBAL_SYMBOLS,exposures

def test_quilt_missing_and_zero():
    q=pd.DataFrame({'1D':[np.nan,0,np.nan],'1W':[np.nan,np.nan,.1]},index=['missing','zero','partial'])
    assert list(quilt_rows(q).index)==['zero','partial']
    assert quilt_rows(q).loc['zero','1D']==0
    assert len(quilt_rows(q,True))==3

def test_shared_history():
    a=pd.DataFrame({'SLV':[20,np.nan]},index=pd.date_range('2025-01-01',periods=2))
    b=pd.DataFrame({'SLV':[21,22],'SPY':[100,101]},index=a.index)
    z=shared_global_prices(a,b,['SLV','VT'])
    assert list(z.columns)==['SLV'] and list(z.SLV)==[20,22]

def test_global_acquisition_membership():
    for t in ['SLV','BNDW','EMB','EMLC','VT','ACWI','URTH','VWO','GHYG','BWX','VEA','IEMG']:
        assert t in GLOBAL_SYMBOLS and t in universe('Global','asset')
        assert group('Global',t)[0]!='Other'
        assert any(r['ticker']==t and r['category']=='asset' for r in exposures())

def test_rotation_coverage():
    idx=pd.date_range('2025-01-01',periods=200)
    b=pd.Series(np.arange(100,300),index=idx,dtype=float)
    z,reason=rotation_status(b,b,idx[0],idx[-1],'W-FRI',12,4,8)
    assert reason=='Available' and (z==100).all().all()
    assert 'Insufficient' in rotation_status(b.tail(2),b,idx[0],idx[-1],'W-FRI',12,4,8)[1]
    assert 'No published' in rotation_status(b.iloc[:0],b,idx[0],idx[-1],'W-FRI',12,4,8)[1]
