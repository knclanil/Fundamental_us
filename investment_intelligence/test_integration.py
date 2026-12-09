import math
from .integration import reverse,metadata_queries,VIEWS
from .engine import dcf

def test_reverse():
    p=dcf(100,0,10,.051,.2,.11)
    assert abs(reverse(100,0,10,.2,p)-.051)<1e-7
    assert math.isnan(reverse(100,0,10,.2,-1))

def test_queries():
    q=dict(metadata_queries(lambda n:n))
    assert set(q)=={'USA','India'}
    assert 'adjusted_close' in q['USA'] and 'p.close price' in q['India']
    assert 'investment_overview' in VIEWS
