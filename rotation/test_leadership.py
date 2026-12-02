import pandas as pd
from rotation.leadership import returns
from rotation.engine import calculate

def test_independent_dates():
    dates=pd.date_range('2024-01-01',periods=40,freq='D');p=pd.Series(range(100,140),index=dates,dtype=float)
    assert len(calculate(p,p.iloc[::2],independent=True))==40
    assert len(calculate(p,p.iloc[:0],independent=True))==40

def test_calendar_and_missing():
    p=pd.DataFrame({'a':[100,110,121],'b':[None,None,10]},index=pd.to_datetime(['2023-12-31','2024-01-31','2024-02-29']))
    q=returns(p,'2024-02-29');assert abs(q.loc['a','YTD']-.21)<1e-10
    assert abs(q.loc['a','1M']-.1)<1e-10
    assert pd.isna(q.loc['b','1M'])
