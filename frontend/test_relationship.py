import pandas as pd
import numpy as np
from relationship import rotation_metrics,network,enrich_memberships,visible_network
from terminal_data import mock,BENCH

def test_network():
    p,n,e,*_=mock('India');r=rotation_metrics(p,BENCH['India'],'Intermediate');s='SBI (SBIN) · demo';v,a,t=visible_network(n,e,s);assert {'India','India Equity','India Banking','India Value'}<=a;assert len(network(n,e,r,s).data)>2
    assert r.loc[BENCH['India'],'Rotation']=='Benchmark'

def test_memberships():
    d=pd.DataFrame([dict(ticker='SBIN',location='India',asset_class='Equity',sector='Banking',portfolio_id='123',category='global_factor',fund_name='Example Value')]);n,e=enrich_memberships({},set(),d,'India');assert len(n)==5 and len(e)==10;assert all(a in n and b in n for a,b in e);assert not enrich_memberships({},set(),d,'USA')[0]

def test_rotation():
    p=pd.DataFrame({'B':np.ones(100),'A':np.exp(np.arange(100)*.01),'C':np.nan});r=rotation_metrics(p,'B','Tactical');assert r.loc['A','RS']>100;assert r.loc['C','Rotation']=='Unavailable'
