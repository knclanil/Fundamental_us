import pytest
import pandas as pd
from rotation.dashboard_model import universe,multi_asset,historical,rrg

def test_registry():
    assert not {'IEF','BIL','BNDX','LQD','HYG'} & universe('Global','asset').keys()
    assert not {'NIFTY_MEDIA','NIFTY_LOW_VOLATILITY_50','WTI','USD_INR'} & universe('India','asset').keys()
    assert 'NIFTY_MEDIA' in universe('India','sector')
    assert 'NIFTY_LOW_VOLATILITY_50' in universe('India','factor')
    assert 'IWM' in universe('USA','factor')

def test_relative():
    idx=pd.date_range('2025-01-01',periods=100)
    p=pd.Series(range(100,200),index=idx);b=pd.Series(100.,index=idx)
    z=historical(p,b,idx[0],idx[-1],'Relative Performance')
    assert z.relative.iloc[-1]==199 and z.excess.iloc[-1]==99
    assert not rrg(p,b,'Daily',12,4).empty
    assert multi_asset(pd.DataFrame({'VT':p,'BNDW':b}),'Global').iloc[-1]==pytest.approx(159.4)
