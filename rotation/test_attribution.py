import pandas as pd
import numpy as np
from rotation.attribution import attribution,price_returns
from rotation.money_flow import PERIODS

def test_attribution():
    links=pd.DataFrame({'ticker':['A','B','A'],'name':['A','B','A'],'level':['Sector','Sector','Factor'],'group':['X','X','Y']})
    returns=pd.DataFrame({p:[10.,-2.] for p in PERIODS},index=['A','B'])
    flow=pd.DataFrame({'ticker':['A','B'],**{'Flow_'+p:[20.,-10.] for p in PERIODS},**{'Turnover_'+p:[100.,100.] for p in PERIODS}})
    z=attribution(links,returns,flow); q=z[z.group.eq('X')]
    assert q['Contribution_1M'].sum()==4
    assert np.allclose(q['Relative return_1M'],[6,-6])
    assert np.allclose(q['Relative flow_1M'],[30,-30])
    assert z.loc[z.group.eq('Y'),'Relative flow_1M'].isna().all()

def test_common_endpoints():
    p=pd.DataFrame({'ticker':['A','A','B'],'date':['2026-01-01','2026-01-02','2026-01-01'],'price':[10,11,20]})
    r=price_returns(p,'2026-01-02'); assert np.isclose(r.loc['A','1D'],10); assert pd.isna(r.loc['B','1D'])
