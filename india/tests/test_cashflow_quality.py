from cashflow_quality import classify, BASE, FX, FLOWS

def check(values):
    return next(classify(('A','ANNUAL','2025-03-31',m,'INR',v) for m,v in values))

def test_fx():
    r=check(list(zip(BASE,['100','130','20']))+[(FX,'10')]);assert r['reason']=='REPORTED_FX_EXPLAINS_DELTA'

def test_missing_fx():
    assert check(zip(BASE,['100','130','20']))['reason']=='FX_NOT_REPORTED'

def test_direct():
    assert check(zip(BASE,['100','120','20']))['status']=='PASS_DIAGNOSTIC'

def test_conflict():
    assert check(list(zip(BASE,['100','120','20']))+[(BASE[0],'90')])['status']=='NOT_EVALUABLE'

def test_residual():
    assert check(list(zip(BASE,['100','130','20']))+[(FX,'2')])['adjusted_delta']==8

def test_missing():
    assert check([(BASE[0],'100')])['reason']=='MISSING_BRIDGE_INPUT'

def test_direct_fx_conflict():
    assert check(list(zip(BASE,['100','120','20']))+[(FX,'10')])['status']=='REVIEW'

def test_flow():
    assert check(list(zip(BASE,['100','120','20']))+list(zip(FLOWS,['30','-5','-5'])))['flow_delta']==0
