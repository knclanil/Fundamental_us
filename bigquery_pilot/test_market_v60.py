from datetime import date
from pathlib import Path
import pytest
from .market_v60 import parse_snapshot, PORTFOLIOS, ASSETS, SECTORS, FACTORS

@pytest.mark.parametrize('ticker',['IWB','IWV','IWM'])
def test_real_bundled_holdings(ticker):
    name,rows=parse_snapshot(Path(f'data/{ticker}_holdings.csv').read_bytes(),date(2026,11,24))
    assert name.startswith('iShares') and len(rows)>100
    assert any(r['ticker']=='AAPL' for r in rows) or ticker=='IWM'

def test_wrong_date():
    with pytest.raises(ValueError,match='date mismatch'):
        parse_snapshot(Path('data/IWB_holdings.csv').read_bytes(),date(2026,11,25))

def test_universe():
    assert len(PORTFOLIOS)==20 and len(SECTORS)==11 and len(FACTORS)==7
    assert len(set(ASSETS+SECTORS+FACTORS))==38
