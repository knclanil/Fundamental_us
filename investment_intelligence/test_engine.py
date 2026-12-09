import math
import pandas as pd
from .engine import graham,lynch,dcf,analyze,REGISTRY
from .monitor import events

def test_valuation():
    assert graham(10,40)==math.sqrt(9000)
    assert math.isnan(graham(-1,40))
    assert lynch(10,.15)==150
    assert math.isnan(dcf(100,0,10,.1,.08,.1))
    assert abs(dcf(100,0,10,0,.2,.1,0)-100)<1e-8

def test_pipeline():
    rows=[];meta=[]
    for i in range(6):
        meta.append(dict(market='India',company_id=str(i),industry='Manufacturing',price=20,relative_3m=.1,per_share_verified=True,bridge_verified=True))
        for y in range(2022,2026):
            vals=dict(revenue=1000*(1.1**(y-2022)),income=100+i,ebit=150+i,equity=500,assets=800,cash=50,ocf=130,capex=-30,eps=10*(1.1**(y-2022)),shares=10,debt=100,tax=30,pretax=130,interest=10,gross=300,current_assets=200,current_liabilities=100,da=20,dividends=10)
            for k,v in vals.items():
                _,label,statement=REGISTRY[k];rows.append(dict(market='India',company_id=str(i),period_end=f'{y}-12-31',metric=label,statement=statement,unit='SHARES' if k=='shares' else 'INR/share' if k=='eps' else 'INR',value=v))
    x=analyze(pd.DataFrame(rows),pd.DataFrame(meta),'2026-06-01');assert len(x)==6;assert x.quality.notna().all();assert x.dcf_base.notna().all();assert (x.fcf==100).all();assert events(x,x,'2026-06-01')==[]
    meta[0]['per_share_verified']=False;meta[0]['bridge_verified']=False
    x=analyze(pd.DataFrame(rows),pd.DataFrame(meta),'2026-06-01');assert math.isnan(x.iloc[0].graham);assert math.isnan(x.iloc[0].dcf_base)
