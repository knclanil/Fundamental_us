import pandas as pd
import numpy as np
from rotation.flow_dashboard import daily,enrich,aggregate,mapping,history
from rotation.money_flow import summarize,screen

def test_group_reconciliation():
    dates=pd.date_range('2024-01-01',periods=260,freq='B')
    bars=pd.concat([pd.DataFrame(dict(ticker=t,date=dates,high=12,low=8,close=c,volume=100)) for t,c in [('A',12),('B',8)]])
    mem=pd.DataFrame(dict(symbol=['A','A','B'],name=['A','A','B'],category=['SECTOR','FACTOR','SECTOR'],index_name=['Tech','Quality','Tech'],industry=['Software','Software','Software']))
    links=mapping(mem,'India'); stats=daily(bars,{'A','B'}); f=screen(enrich(summarize(bars,{'A','B'}),stats)); g=aggregate(f,links[links.level.eq('Sector')],'1M').iloc[0]
    assert g.members==2 and g.covered==2
    assert g['Net flow']==8400 and g.Positive+g.Negative==g['Net flow']
    assert np.isclose(g['1M'],.2)
    assert history(stats,links).query("level == 'Market'").money.sum()==104000

def test_india_overlapping_indices_are_not_sector_conflicts():
    mem=pd.DataFrame(dict(symbol=['BANK','BANK','BANK','OTHER','MISSING'],name=['Bank','Bank','Bank','Other','Missing'],category=['SECTOR','SECTOR','FACTOR','FACTOR','FACTOR'],index_name=['Nifty Bank','Nifty Financial Services','Quality','Quality','Quality'],industry=['Financial Services']*3+['Capital Goods',None]))
    links=mapping(mem,'India')
    assert links.query("level == 'Sector'").set_index('ticker').group.to_dict()=={'BANK':'Financial Services','OTHER':'Capital Goods','MISSING':'Sector not available'}
    assert len(links.query("ticker == 'BANK' and level == 'Sectoral Index'"))==2
    assert len(links.query("ticker == 'BANK' and level == 'Factor'"))==1
    assert links.query("level == 'Industry'").group.eq('Industry not available').all()
