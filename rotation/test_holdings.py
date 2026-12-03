import pandas as pd
from rotation.holdings import network,metric

def test_network():
    dates=pd.date_range('2024-01-01',periods=40,freq='W-FRI'); end=dates[-2]
    idx=pd.DataFrame({'M':100.,'S':100.,'F':100.},index=dates)
    prices=pd.DataFrame({'A':[100-i for i in range(40)]},index=dates)
    mem=pd.DataFrame([dict(isin='IN1',symbol='A',name='A',index_code=k,index_name=k,category=c) for k,c in [('S','SECTOR'),('F','FACTOR')]])
    nodes,edges=network(mem,prices,idx,'M',end)
    assert len(nodes)==3 and len(edges)==2
    assert all(e['status']=='Lagging' for e in edges)
    prices.iloc[-1]=9999
    assert network(mem,prices,idx,'M',end)==(nodes,edges)
    assert metric(prices.A.iloc[:-2],idx.M,end)['status']=='Unavailable'
