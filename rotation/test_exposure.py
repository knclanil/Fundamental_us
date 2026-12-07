import pandas as pd
from rotation.exposure import exposure

def test_directional_exposure():
    m=pd.DataFrame([('A','Sector','Banks'),('B','Sector','Banks'),('A','Factor','Value'),('A','Factor','Quality'),('C','Factor','Value'),('A','Factor','Value')],columns=['ticker','level','group'])
    p,n,c=exposure(m,'sector'); assert p.loc['Banks','Value']==50 and p.loc['Banks','Quality']==50
    p,n,c=exposure(m,'factor'); assert p.loc['Value','Banks']==50 and p.loc['Value','Sector unavailable']==50
    assert (p.sum(axis=1)==100).all()
