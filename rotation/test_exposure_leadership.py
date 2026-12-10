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

def test_partial_acquisition_uses_common_covered_session():
    dates=pd.bdate_range('2025-01-01',periods=300)
    p=pd.DataFrame([(t,d,100+i*k) for t,k in [('A',2),('B',1),('C',3)] for i,d in enumerate(dates) if t=='A' or i<298],columns=['ticker','date','price'])
    links=pd.DataFrame([(t,t,'Factor','F') for t in ['A','B','C','D']],columns=['ticker','name','level','group'])
    z,h=analyze(p,links,coverage_anchor=True)
    assert h.Date.max()==dates[-3]
    assert z.Status.ne('Unavailable').sum()==3
    assert z.loc[z.ticker.eq('D'),'Price availability'].iloc[0]=='No matched price history'
    assert z['Latest published price date'].max()==dates[-1]

def test_nullable_parquet_types():
    dates=pd.bdate_range('2025-01-01',periods=300)
    p=pd.DataFrame([(t,d,100+i*k) for t,k in [('A',2),('B',1)] for i,d in enumerate(dates)],columns=['ticker','date','price'])
    p['price']=p.price.astype('Float64'); p['ticker']=p.ticker.astype('string')
    links=pd.DataFrame([(t,t,'Factor','F') for t in ['A','B','C']],columns=['ticker','name','level','group']).astype('string')
    for anchor in (False,True):
        z,h=analyze(p,links,coverage_anchor=anchor)
        assert z.Status.ne('Unavailable').sum()==2
        assert z.loc[z.ticker.eq('C'),'Status'].iloc[0]=='Unavailable'
