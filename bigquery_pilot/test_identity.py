from datetime import date
from .identity import verify,merged_facts,annotate
import pytest
class Client:
    def get_json(self,url):
        cik=int(url.split('CIK')[-1].split('.')[0]); return dict(cik=cik,name='Registrant',tickers=['XOM'] if cik==2115436 else [],filings={'recent':dict(form=['10-Q'],filingDate=['2026-11-02'],accessionNumber=['a'],reportDate=['2026-09-30'])})
    def company_facts(self,cik):
        rows=[dict(end='2026-06-30',filed='2026-08-01',accn='a',val=1)]
        if cik==34088: rows += [dict(end='2025-12-31',filed='2026-02-01',accn='b',val=2),dict(end='2026-09-30',filed='2026-11-01',accn='c',val=3)]
        return dict(cik=cik,entityName='Registrant',facts={'us-gaap':{'Assets':{'units':{'USD':rows}}}})
def test_transition():
    c=Client(); identity=verify(c,'XOM',2115436,[dict(ticker='XOM',cik_str=2115436)],date(2026,11,29))
    p,a=merged_facts(c,identity)
    assert p['cik']==2115436
    assert len(p['facts']['us-gaap']['Assets']['units']['USD'])==2
    assert annotate({'accession':'b'},a)['company_facts_ciks']==['0000034088']
def test_conflict():
    with pytest.raises(ValueError): verify(Client(),'XOM',2115436,[dict(ticker='XOM',cik_str=34088)],date.today())
