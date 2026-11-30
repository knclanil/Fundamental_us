from datetime import date
from .expanded import CATALOG,pick
from fundamentals.q4_completion import complete_q4

def test_catalog():
    assert len(CATALOG)==73

def test_exact_duration_and_conflict():
    r=dict(start='2025-06-29',end='2025-09-27',filed='2025-10-30',form='10-K',accn='a',val=2)
    p={'facts':{'us-gaap':{'EarningsPerShareBasic':{'units':{'USD/shares':[r,dict(r,start='2024-09-29',val=7)]}}}}}
    assert pick(p,'EarningsPerShareBasic','USD/shares',r['end'],r['start'],date(2026,1,1))['val']==2
    p['facts']['us-gaap']['EarningsPerShareBasic']['units']['USD/shares'].append(dict(r,val=3))
    assert pick(p,'EarningsPerShareBasic','USD/shares',r['end'],r['start'],date(2026,1,1)) is None

def test_q4_shared_missing_metrics():
    annual=dict(period_type='annual',fiscal_year=2025,period_end='2025-09-27',metrics={'liabilities_noncurrent':30,'liabilities_and_stockholders_equity':100},metric_sources={m:{'end':'2025-09-27','start':None} for m in ('liabilities_noncurrent','liabilities_and_stockholders_equity')})
    quarters=[dict(period_type='quarterly',fiscal_year=2025,fiscal_period=f'Q{i}',period_end=d) for i,d in enumerate(('2024-12-28','2025-03-29','2025-06-28'),1)]
    values,_=complete_q4(annual,quarters)
    assert values==annual['metrics']
