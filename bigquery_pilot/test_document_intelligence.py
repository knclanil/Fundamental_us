from bs4 import BeautifulSoup
from decimal import Decimal
from .html_eps import parse_html_eps

def test_indented_labels_and_split_date():
    html='''<table><tr><td></td><td></td><td>Three months ended</td></tr><tr><td></td><td></td><td>September 24,2022</td></tr><tr><td>Earnings per share</td><td></td><td></td></tr><tr><td></td><td>Basic (1)</td><td>1.25</td></tr><tr><td></td><td>Diluted</td><td>1.20</td></tr></table>'''
    assert parse_html_eps(BeautifulSoup(html,'html.parser'),'2022-09-24')=={'eps_basic':Decimal('1.25'),'eps_diluted':Decimal('1.20')}

def test_reject_annual():
    html='<table><tr><td></td><td>Year ended September 24, 2022</td></tr><tr><td>Basic earnings per share</td><td>5.00</td></tr></table>'
    diagnostics=[]
    assert not parse_html_eps(BeautifulSoup(html,'html.parser'),'2022-09-24',diagnostics)
    assert diagnostics[0]['reason']=='NO_EXACT_QUARTER_COLUMN'
