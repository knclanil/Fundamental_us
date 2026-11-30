from datetime import date
from decimal import Decimal
from bs4 import BeautifulSoup
from .earnings import parse_eps
from .expanded import expand

def test_reported_shares_and_eps():
    html='''<xbrli:context id="q"><xbrli:startDate>2025-10-01</xbrli:startDate><xbrli:endDate>2025-12-31</xbrli:endDate></xbrli:context><xbrli:unit id="s"><xbrli:measure>shares</xbrli:measure></xbrli:unit><ix:nonFraction name="us-gaap:WeightedAverageNumberOfSharesOutstandingBasic" contextRef="q" unitRef="s" scale="6">123.4</ix:nonFraction><ix:nonFraction name="us-gaap:EarningsPerShareBasic" contextRef="q" unitRef="s">2</ix:nonFraction>'''
    assert parse_eps(BeautifulSoup(html,'html.parser'),'2025-12-31')=={'weighted_average_basic':Decimal('123400000')}

def test_opening_cash():
    fact=dict(end='2024-12-31',val=100,form='10-K',filed='2025-02-01',accn='a')
    payload={'facts':{'us-gaap':{'CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents':{'units':{'USD':[fact]}}}}}
    row=dict(fiscal_year=2025,fiscal_period='Q1',period_end='2025-03-31',metrics={'net_income':10},metric_sources={'net_income':{'start':'2025-01-01'}})
    expand(payload,[row],date(2025,5,1))
    assert row['metrics']['beginning_cash']==100
    assert 'cash_flow_net_income' not in row['metrics']
