from datetime import date
from unittest.mock import patch
from .model import financial_rows
from .universe import combine,UNIVERSE
from .earnings import parse_eps
from bs4 import BeautifulSoup

def test_company_keys():
    row=dict(period_type='annual',period_end='2025-12-31',fiscal_year=2025,fiscal_period='FY',metrics={'assets':100},metric_sources={})
    with patch('bigquery_pilot.model.normalize',return_value=[row]):
        a=financial_rows({'cik':19617},date.today(),cik=19617)
        b=financial_rows({'cik':2115436},date.today(),cik=2115436)
    assert a['ft_financials'][0]['fact_id']!=b['ft_financials'][0]['fact_id']
    assert a['dm_metric']==b['dm_metric']
    assert len(combine([a,b],{'dm_metric':('metric_id',),'ft_financials':('fact_id',)})['dm_metric'])==1
    assert len(UNIVERSE)==5

def test_eps_exact_quarter():
    html='''<xbrli:unit id="u"><xbrli:measure>iso4217:USD</xbrli:measure><xbrli:measure>xbrli:shares</xbrli:measure></xbrli:unit><xbrli:context id="q"><xbrli:startDate>2025-07-01</xbrli:startDate><xbrli:endDate>2025-09-30</xbrli:endDate></xbrli:context><ix:nonFraction name="us-gaap:EarningsPerShareBasic" contextRef="q" unitRef="u">1.25</ix:nonFraction>'''
    assert parse_eps(BeautifulSoup(html,'html.parser'),'2025-09-30')=={'eps_basic':1.25}
    assert parse_eps(BeautifulSoup(html,'html.parser'),'2025-12-31')=={}


def test_xom_fixed_cik():
    assert UNIVERSE["XOM"] == (2115436, "energy")
