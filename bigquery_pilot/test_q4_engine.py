from datetime import date
from .q4_engine import recover_q4

def test_exact_ytd_and_snapshot():
    def row(q,end,metrics=None,sources=None):
        return dict(fiscal_year=2025,fiscal_period=q,period_end=end,metrics=metrics or {},metric_sources=sources or {})
    a=row('FY','2025-12-31',{'liabilities_noncurrent':30},{'liabilities_noncurrent':{'method':'RECOVERED_YAHOO'}})
    b=row('Q3','2025-09-30',{'ending_cash':20},{'ending_cash':{'tag':'cash'}})
    c=row('Q4','2025-12-31')
    def fact(end,val,form,filed):return dict(start='2025-01-01',end=end,val=val,form=form,filed=filed,accn=form)
    p={'facts':{'us-gaap':{'Revenues':{'units':{'USD':[fact(a['period_end'],100,'10-K','2026-02-01'),fact(b['period_end'],70,'10-Q','2025-11-01')]}}}}}
    recover_q4(p,[a,b,c],date(2026,3,1),'AAPL')
    assert c['metrics']=={'liabilities_noncurrent':30,'revenue':30,'beginning_cash':20}
    assert c['metric_sources']['revenue']['method']=='fy_minus_9m'
    assert 'eps_basic' not in c['metrics']
