import numpy as np
import pandas as pd
from rotation.correlation import *

def sample():
    x=np.linspace(-.02,.02,63);return pd.DataFrame({'a':x,'b':2*x,'c':-x,'d':x+.001},index=pd.bdate_range('2025-01-01',periods=63))
def test_metrics():
    t=compare(sample(),'a',63);assert np.isclose(t.loc['b','Beta'],2);assert np.isclose(t.loc['c','Pearson'],-1);assert np.isclose(t.loc['d','Tracking error (%)'],0);assert np.isclose(t.loc['d','Return distance (%)'],.1)
def test_stale():
    r=sample();r.iloc[-1,1]=np.nan;assert pd.isna(compare(r,'a',63).loc['b','Pearson']);assert pd.isna(matrix(r,63).loc['a','b'])
def test_missing():
    p=pd.DataFrame({'a':[100,np.nan,110,111]},index=pd.date_range('2025-01-01',periods=4));assert returns(p).a.isna().sum()==3

def test_conflicts():
    d=pd.DataFrame({'ticker':['a']*3,'date':['2025-01-01']*2+['2025-01-02'],'price':[1,2,3]});assert pd.isna(prices_wide(d).iloc[0,0])

def test_short():assert compare(sample().tail(5),'a',5).Pearson.isna().all()
def test_rolling():assert np.isclose(rolling(sample(),'a','b',21).dropna().iloc[-1],1)
def test_weekly():
    p=pd.DataFrame({'a':np.arange(63)+100},index=pd.bdate_range('2025-01-01',periods=63));assert len(returns(p,'Weekly'))>5
