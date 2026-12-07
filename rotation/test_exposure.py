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


def test_all_company_scopes():
    from rotation.exposure import exposure_companies
    m=pd.DataFrame([('A','Alpha','Sector','Banks'),('B','Beta','Sector','Banks'),('A','Alpha','Factor','Value'),('A','Alpha','Factor','Quality'),('C','Gamma','Factor','Value')],columns=['ticker','name','level','group'])
    for direction,row,expected in [('sector','Banks',{'A','B'}),('factor','Value',{'A','C'})]:
        assert set(exposure_companies(m,direction,row,None).ticker)==expected
        assert set(exposure_companies(m,direction,None,None).ticker)==expected
    assert set(exposure_companies(m,'sector',None,'Value').ticker)=={'A'}
    assert set(exposure_companies(m,'factor',None,'Sector unavailable').ticker)=={'C'}


def test_multiple_company_scopes():
    from rotation.exposure import exposure_companies
    m=pd.DataFrame([('A','Alpha','Sector','Banks'),('B','Beta','Sector','Tech'),('C','Gamma','Sector','Banks'),('D','Delta','Factor','Value'),('A','Alpha','Factor','Value'),('A','Alpha','Factor','Quality'),('B','Beta','Factor','Quality')],columns=['ticker','name','level','group'])
    assert set(exposure_companies(m,'sector',['Banks','Tech'],['Value','Quality']).ticker)=={'A','B'}
    assert set(exposure_companies(m,'sector',['Banks'],[]).ticker)=={'A','C'}
    assert set(exposure_companies(m,'factor',['Value','Quality'],['Tech','Sector unavailable']).ticker)=={'B','D'}
    assert set(exposure_companies(m,'factor',[],[]).ticker)=={'A','B','D'}
    assert exposure_companies(m,'sector',['Banks'],['Missing']).empty


def test_unique_axis_totals():
    from rotation.exposure import exposure_with_totals
    m=pd.DataFrame([('A','Sector','Banks'),('B','Sector','Banks'),('C','Sector','Tech'),('A','Factor','Value'),('A','Factor','Quality'),('C','Factor','Quality'),('D','Factor','Value')],columns=['ticker','level','group'])
    t='Total (unique)'
    p,c=exposure_with_totals(m,'sector')
    assert c.loc['Banks',t]==1 and p.loc['Banks',t]==50
    assert c.loc[t,t]==2 and abs(p.loc[t,t]-200/3)<1e-9
    assert c.loc[t,'Quality']==2
    p,c=exposure_with_totals(m,'factor')
    assert c.loc[t,t]==3 and p.loc[t,t]==100
    assert c.loc[t,'Sector unavailable']==1
    assert (p[t]==100).all()
