from bigquery_pilot.recover_quarterly_metrics import select, recover

def test_recovery():
    def row(val,end,start=None,fp='FY',form='10-K'):
        r=dict(val=val,end=end,fy=2025,fp=fp,form=form,accn='a',filed='2025-11-01')
        if start:r['start']=start
        return r
    end='2025-09-27'; start='2025-06-29'
    tags={'NetIncomeLoss':{'USD':[row(100,end,'2024-09-29'),row(20,'2025-06-28','2025-03-30','Q3','10-Q')]},'EarningsPerShareBasic':{'USD/shares':[row(7,end,'2024-09-29'),row(2,end,start)]},'Liabilities':{'USD':[row(100,end)]},'LiabilitiesCurrent':{'USD':[row(40,end)]},'LiabilitiesAndStockholdersEquity':{'USD':[row(150,end)]}}
    payload={'facts':{'us-gaap':{k:{'units':v} for k,v in tags.items()}}}
    result={r['metric']:r for r in recover(payload,2025,'Q4')}
    assert result['eps_basic']['value']==2
    assert result['eps_diluted']['value'] is None
    assert result['liabilities_noncurrent']['value']==60
    assert result['liabilities_and_stockholders_equity']['value']==150
    assert select(payload,'EarningsPerShareBasic','USD/shares',end) is None
