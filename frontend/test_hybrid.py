import pandas as pd
import numpy as np
from hybrid import breadth,drawdown,capture,exposure_ranking,latest_regime
from terminal_charts import metrics,rotation

def test_missing_history():
    p=pd.DataFrame({'B':range(1,11),'A':range(2,12)},index=pd.bdate_range('2025-01-01',periods=10));assert metrics(p,'B','5Y')[0].isna().all();assert breadth(p).isna().all().all();assert metrics(p,'B','1W')[1]['B']==0

def test_risk():
    s=pd.Series([100,110,99]);dd,c=drawdown(s);assert np.isclose(dd.iloc[-1],-.1);assert np.isclose(c,-.1)
    d=pd.DataFrame({'A':[.02,-.01],'B':[.01,-.02]});z=capture(d,'B',['A']);assert z.loc['A','up']==200;assert z.loc['A','down']==50

def test_rank():
    assert list(exposure_ranking({'a':'Holding','b':'Asset'},pd.Series({'a':1,'b':2})).index)==['b'];assert latest_regime(pd.DataFrame(),'USA')=='N/A'
