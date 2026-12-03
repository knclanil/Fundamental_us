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
    from rotation.asset_registry import US_ASSETS
    assert set(ASSETS) == set(US_ASSETS) | {"^VIX"}
    for symbols in (ASSETS, SECTORS, FACTORS):
        assert len(symbols) == len(set(symbols))
    # IWM intentionally belongs to both asset and factor categories.
    assert set(ASSETS) & set(FACTORS) == {"IWM"}
    assert not set(SECTORS) & (set(ASSETS) | set(FACTORS))
    assert {"VTI", "MGC", "SPY", "IJH", "IJR", "IWC", "AGG", "GOVT",
            "LQD", "HYG", "GLD", "SLV", "DBC", "VNQ", "IFRA", "BIL",
            "SGOV", "UUP"} <= set(ASSETS)
