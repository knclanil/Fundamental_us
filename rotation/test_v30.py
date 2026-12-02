import pytest
import pandas as pd
from rotation.v30 import parse_flows,validation

def test_flows():
    a=dict(date='02-Dec-2026',buyValue='100',sellValue='80',netValue='20')
    assert len(parse_flows([dict(a,category='FII/FPI'),dict(a,category='DII')]))==2
    with pytest.raises(ValueError):parse_flows([dict(a,category='DII')])

def test_forward():
    d=pd.DataFrame(dict(scope='USA',category='asset',ticker='X',date=pd.date_range('2020-01-01',periods=7),price=range(1,8),benchmark_price=1,lifecycle='Recovery',event='transition'))
    x=validation(d);assert len(x)==2;assert x.iloc[0].forward_return==5
