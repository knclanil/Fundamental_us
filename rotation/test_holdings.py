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

def test_custom_period_independent_of_rotation():
    dates=pd.date_range('2024-01-01',periods=40,freq='W-FRI')
    p=pd.Series(range(100,140),index=dates);b=pd.Series(100.,index=dates)
    a=metric(p,b,dates[-1],start=dates[-5]);c=metric(p,b,dates[-1],start=dates[-10])
    assert a['rs']==c['rs'] and a['rm']==c['rm']
    assert abs(a['return_pct']-100*(139/135-1))<1e-9
    assert a['excess']!=c['excess']
    assert metric(p,b,dates[-1],start=dates[0]-pd.Timedelta(days=30))['return_pct'] is None

def test_comparison_returns():
    from rotation.holdings import comparison_returns
    dates=pd.bdate_range('2024-01-01','2025-02-03')
    p=pd.Series(range(100,100+len(dates)),index=dates,dtype=float); b=pd.Series(100.,index=dates)
    end=dates[-2]; t=comparison_returns(p,b,end)
    assert abs(t.loc['Holding return (%)','1D']-100*(p.loc[end]/p.iloc[-3]-1))<1e-9
    assert t.loc['Excess return (pp)','1Y']==t.loc['Holding return (%)','1Y']
    assert comparison_returns(p.iloc[-5:],b,dates[-1])['1Y'].isna().all()
    assert comparison_returns(p.drop(end),b,end).isna().all().all()


def test_multi_comparison():
    from rotation.holdings import multi_comparison
    dates=pd.bdate_range('2024-01-01','2025-02-03')
    idx=pd.DataFrame({'M':100.,'S':100.,'F':100.},index=dates)
    prices=pd.DataFrame({'A':range(100,100+len(dates)),'B':100.},index=dates)
    mem=pd.DataFrame([dict(isin=k,symbol=k,name=k,index_code='S',index_name='Sector',category='SECTOR') for k in ['A','B']])
    nodes,edges=network(mem,prices,idx,'M',dates[-1])
    t=multi_comparison(nodes,edges,prices,idx,'M',dates[-1],list(nodes))
    assert len(t)==15
    assert set(t.Entity)=={'A','B','Sector'}
    assert (t.loc[t.Entity=='B','1Y']==0).all()
    assert (t.loc[(t.Entity=='A')&(t.Metric=='Excess (pp)'),'1Y']>0).all()


def test_related_relationships_preserve_provenance():
    from rotation.holdings import related_relationships
    nodes={'company:A': {'name':'Company A'}, 'index:S': {'name':'Sector S'}, 'index:F': {'name':'Factor F'}}
    edges=[dict(company='company:A',index='index:S',relationship='Sector classification',excess=2),
           dict(company='company:A',index='index:F',relationship='Reported ETF membership',excess=3)]
    rows=related_relationships(nodes,edges,'company:A')
    assert [r['connected_entity'] for r in rows]==['Sector S','Factor F']
    assert [r['relationship'] for r in rows]==[e['relationship'] for e in edges]
    assert related_relationships(nodes,edges,'index:S')[0]['connected_entity']=='Company A'
    assert 'connected_entity' not in edges[0]
    assert related_relationships(nodes,edges,'missing')==[]
