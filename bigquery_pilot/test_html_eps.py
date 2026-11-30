from bs4 import BeautifulSoup
from decimal import Decimal
from .html_eps import parse_html_eps

def test_explicit_quarter():
    html='<table><tr><th>Metric</th><th>Three months ended December 31, 2025</th><th>Year ended December 31, 2025</th></tr><tr><td>Basic earnings per share</td><td>1.25</td><td>5.00</td></tr><tr><td>Diluted earnings per share</td><td>(1.20)</td><td>4.80</td></tr><tr><td>Adjusted diluted earnings per share</td><td>2.00</td><td>8.00</td></tr></table>'
    assert parse_html_eps(BeautifulSoup(html,'html.parser'),'2025-12-31')=={'eps_basic':Decimal('1.25'),'eps_diluted':Decimal('-1.20')}
    assert not parse_html_eps(BeautifulSoup(html,'html.parser'),'2024-12-31')

def test_annual_only():
    assert not parse_html_eps(BeautifulSoup('<table><tr><th>Metric</th><th>Year ended December 31, 2025</th></tr><tr><td>Basic earnings per share</td><td>5.00</td></tr></table>','html.parser'),'2025-12-31')
