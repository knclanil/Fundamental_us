from datetime import date
from .historical import discover
from .html_eps import parse_html_eps
from bs4 import BeautifulSoup
from decimal import Decimal

def test_archive():
    empty=dict(form=[],filingDate=[],accessionNumber=[],primaryDocument=[])
    class Client:
        def get_json(self,url):
            if url.endswith('old.json'): return dict(form=['8-K','8-K'],filingDate=['2023-01-25']*2,accessionNumber=['a','b'],primaryDocument=['a.htm','b.htm'],items=['2.02','5.02'])
            return {'filings':{'recent':empty,'files':[dict(name='old.json',filingFrom='2022-01-01',filingTo='2023-12-31')]}}
    assert list(discover(Client(),1,'2022-12-31',date(2024,1,1),{},[]))==[('8-K','2023-01-25','a','a.htm')]

def test_split_header():
    html='''<table><tr><td></td><td>Three months ended</td><td>Year ended</td></tr><tr><td></td><td>September 24, 2022</td><td>September 24, 2022</td></tr><tr><td>Earnings per share</td><td></td><td></td></tr><tr><td>Basic</td><td>1.25</td><td>5.00</td></tr><tr><td>Diluted</td><td>1.20</td><td>4.80</td></tr></table>'''
    assert parse_html_eps(BeautifulSoup(html,'html.parser'),'2022-09-24')=={'eps_basic':Decimal('1.25'),'eps_diluted':Decimal('1.20')}
