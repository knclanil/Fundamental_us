from types import SimpleNamespace
from datetime import date
import pandas as pd
from .yahoo import recover

def test_exact_period_missing_only_and_conflicts():
    frame=pd.DataFrame({'2025-12-31':[2,3,100,900], '2025-12-30':[99,99,99,99]},index=['Basic EPS','Diluted EPS','Basic Average Shares','Total Revenue'])
    stock=SimpleNamespace(quarterly_income_stmt=frame)
    row=dict(period_type='quarterly',period_end='2025-12-31',metrics={'eps_diluted':1},metric_sources={})
    result=recover([row],stock,'AAPL','technology',date(2026,1,31))
    assert row['metrics']=={'eps_diluted':1,'eps_basic':2,'weighted_average_basic':100}
    assert result['after']-result['before']==2
    assert result['counts']=={'RECOVERED_YAHOO':2,'CONFLICT':1,'REVIEW_REQUIRED':1}
    assert row['metric_sources']['eps_basic']['method']=='RECOVERED_YAHOO'

def test_no_nearest_date_or_nonfinite():
    stock=SimpleNamespace(quarterly_income_stmt=pd.DataFrame({'2025-12-30':[2],'2025-12-31':[float('nan')]},index=['Basic EPS']))
    row=dict(period_type='quarterly',period_end='2025-12-31',metrics={},metric_sources={})
    assert recover([row],stock,'AAPL','technology',date(2026,1,31))['after']==0
