import pandas as pd
from rotation.calendar_filters import resolve
from rotation.asset_registry import US_ASSETS, group

def test_relative_rolls():
    a,b=resolve('Last 1 Year','2024-02-29','2010-01-01')
    assert a==pd.Timestamp('2023-02-28')
    assert resolve('Last 1 Year','2024-03-01','2010-01-01')[0]==pd.Timestamp('2023-03-01')

def test_previous_and_fixed():
    assert resolve('Previous Quarter','2025-05-01','2010-01-01')==(pd.Timestamp('2025-01-01'),pd.Timestamp('2025-03-31'))
    assert resolve('Custom Absolute','2025-05-01','2010-01-01',start='2024-01-01',finish='2024-12-31')==resolve('Custom Absolute','2025-06-01','2010-01-01',start='2024-01-01',finish='2024-12-31')

def test_capitalization():
    assert {'VTI','SPY','MGC','IWB','IJH','IWM','IWC'}<=US_ASSETS.keys()
    assert group('USA','MGC')==('Equity','Mega Cap')
