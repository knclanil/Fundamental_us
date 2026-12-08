import pandas as pd
from rotation.exposure_leadership import analyze

def test_peer_ranks_and_missing():
    dates=pd.bdate_range('2025-01-01',periods=300)
    p=pd.DataFrame([(t,d,100+i*k) for t,k in [('A',2),('B',1)] for i,d in enumerate(dates)],columns=['ticker','date','price'])
    links=pd.DataFrame([(t,t,'Factor','F') for t in ['A','B','C']],columns=['ticker','name','level','group'])
    z,h=analyze(p,links); z=z.set_index('ticker')
    assert z.loc['A','Status']=='Leader' and z.loc['B','Status']=='Lagger'
    assert z.loc['C','Status']=='Unavailable'
    assert z.loc['A','Percentile']==100 and z.loc['B','Percentile']==0
    assert h.Date.nunique()>4
