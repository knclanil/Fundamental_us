import numpy as np
import pandas as pd
from rotation.engine import calculate,score

def test_flat_relative():
    d=pd.date_range('2020-01-01',periods=400,freq='B');p=pd.Series(np.arange(400)+100.,index=d)
    x=calculate(p,p);assert x.intermediate_rs.iloc[-1]==100;assert x.intermediate_rm.iloc[-1]==100;assert x.intermediate_quadrant.iloc[-1]=='NEUTRAL'
    assert x.strategic_rm.iloc[:315].isna().all()

def test_no_future_leakage():
    d=pd.date_range('2020-01-01',periods=400,freq='B');p=pd.Series(np.arange(400)+100.,index=d);b=p**.8
    pd.testing.assert_frame_equal(calculate(p,b).iloc[:350],calculate(p.iloc[:350],b.iloc[:350]))

def test_missing_dates():
    d=pd.date_range('2020-01-01',periods=100,freq='B');p=pd.Series(100.,index=d);assert len(calculate(p,p.iloc[::2]))==50
