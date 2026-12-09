import pandas as pd
from .history import calculate

def test_periods():
    rows=[]
    for freq,day,rev in [('annual','2024-12-31',100),('annual','2025-12-31',120),('quarterly','2025-12-31',30)]:
        for metric,value in [('revenue',rev),('net_income',10),('operating_cash_flow',12),('capex',2),('assets',100)]:
            rows.append(dict(market='USA',company_id='1',frequency=freq,period_end=day,metric=metric,value=value,unit='USD',statement=''))
    x=calculate(pd.DataFrame(rows));assert len(x)==3
    a=x[x.frequency.eq('annual')].iloc[-1];assert abs(a.revenue_growth-.2)<1e-8 and a.fcf==10
    assert x[x.frequency.eq('quarterly')].fcf.isna().all()
