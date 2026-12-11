import numpy as np
import pandas as pd
from rotation.money_flow import metrics,screen,summarize

def bars():
    return pd.DataFrame(dict(ticker='X',date=pd.bdate_range('2024-01-01',periods=300),high=12,low=8,close=11,volume=[100]*280+[200]*20))

def test_metrics():
    b=bars();m=metrics(b,b.date.max());assert m['CMF_1M']==.5;assert np.isclose(m['RVOL'],200/140);assert m['Flow_1D']==1100
    assert m['CMF_YTD']==.5

def test_invalid_and_flat():
    b=bars();b.loc[299,'high']=11;b.loc[299,'low']=11
    assert metrics(b,b.date.max())['CMF_1D']==0
    b.loc[299,'volume']=np.nan;assert np.isnan(metrics(b,b.date.max())['CMF_1M'])

def test_screen():
    b=bars();f=summarize(b,['X','MISSING']);f.loc[f.ticker.eq('X'),'CMF_3M']=.1
    s=screen(f);assert s.iloc[0]['Strong Momentum'];assert s.iloc[1].Status=='Unavailable'
    assert s.iloc[0]['Extended flow']

def test_crossing():
    b=bars();f=summarize(b,['X']);f['Previous_1W']=0;f['Previous_1M']=0;f['CMF_6M']=-.1
    assert screen(f).iloc[0]['Early Rotation']
    f['CMF_1M']=-.1;assert screen(f).iloc[0]['Buffered Exit']

def test_staggered_updates():
    b=bars(); y=b.iloc[:-2].assign(ticker='Y'); z=pd.concat([b,y],ignore_index=True)
    f=summarize(z,['X','Y','MISSING']).set_index('ticker')
    assert f.loc['X','as_of']==y.date.max()
    assert f.loc['Y','CMF_1Y']==.5
    assert f.loc['MISSING','data_status']=='Missing history'
    individual=summarize(z,['X','Y'],mode='individual').set_index('ticker')
    assert individual.loc['X','as_of']==b.date.max()

def test_conflicting_session_not_silently_dropped():
    b=bars(); extra=b.iloc[[-1]].assign(close=10)
    f=summarize(pd.concat([b,extra]),['X'],mode='individual')
    assert np.isnan(f.iloc[0]['CMF_1M'])
