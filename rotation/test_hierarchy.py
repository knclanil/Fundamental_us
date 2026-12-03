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


def test_direct_drill_all_markets():
    from rotation.hierarchy import exposures_level
    for scope, cls, required in [('Global','Equity',['VT','URTH','VWO']),('Global','Fixed Income',['BNDW','BWX','EMB']),('Global','Commodities',['GLD','SLV']),('USA','Equity',['VTI','SPY','MGC','IJH','IJR','IWC']),('India','Equity',['NIFTY_500','NIFTY_50','NIFTY_MIDCAP_150','NIFTY_SMALLCAP_250','NIFTY_MICROCAP_250']),('India','Fixed Income',['GSEC_10Y','LTGILTBEES.NS','EBBETF0430.NS']),('India','Commodities',['GOLDBEES.NS','SILVERBEES.NS'])]:
        labels=universe(scope,'asset')
        names,z,proxy=exposures_level(scope,labels,pd.DataFrame({required[0]:[100,101]}),cls)
        assert set(required)<=set(names)
        assert z[required[0]].tolist()==[100,101]
        assert z[required[1]].isna().all()
        assert proxy[required[0]]==required[0]
