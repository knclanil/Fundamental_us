import pandas as pd
from rotation.hierarchy import level, quadrant, unique_colors
from rotation.dashboard_model import universe

def test_global_levels():
    labels=universe('Global','asset');p=pd.DataFrame({'VT':[100,101],'SLV':[20,21]})
    names,z,proxy=level('Global',labels,p)
    assert len(names)==7 and z['node:Equity'].tolist()==[100,101]
    assert z['node:Fixed Income'].isna().all() and proxy['node:Real Assets'] is None
    names,z,proxy=level('Global',labels,p,'Commodities','Precious Metals')
    assert 'SLV' in names and z.SLV.tolist()==[20,21]
    assert z.GLD.isna().all()

def test_colors():
    assert [quadrant(a,b) for a,b in [(101,101),(99,101),(101,99),(99,99),(100,100)]]==['Leading','Improving','Weakening','Lagging','Neutral']
    c=unique_colors([str(i) for i in range(200)])
    assert len(set(c.values()))==200
