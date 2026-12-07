import pandas as pd
from rotation.exposure import exposure

def test_directional_exposure():
    m=pd.DataFrame([('A','Sector','Banks'),('B','Sector','Banks'),('A','Factor','Value'),('A','Factor','Quality'),('C','Factor','Value'),('A','Factor','Value')],columns=['ticker','level','group'])
    p,n,c=exposure(m,'sector'); assert p.loc['Banks','Value']==50 and p.loc['Banks','Quality']==50
    p,n,c=exposure(m,'factor'); assert p.loc['Value','Banks']==50 and p.loc['Value','Sector unavailable']==50
    assert (p.sum(axis=1)==100).all()

def test_company_details_reconcile():
    from rotation.exposure import exposure_companies
    m=pd.DataFrame([('A','Alpha Bank','Sector','Banks'),('B','Beta Bank','Sector','Banks'),('A','Alpha Bank','Factor','Value'),('C','Gamma','Factor','Value'),('A','Alpha Bank','Factor','Value')],columns=['ticker','name','level','group'])
    for direction in ['sector','factor']:
        p,n,c=exposure(m,direction)
        for row in c.index:
            for col in c.columns:
                detail=exposure_companies(m,direction,row,col)
                assert len(detail)==c.loc[row,col]
    assert exposure_companies(m,'factor','Value','Sector unavailable').name.tolist()==['Gamma']
