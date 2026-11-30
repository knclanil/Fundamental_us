from datetime import date
from types import SimpleNamespace
import pytest
from .identity import verify
from .price_recovery import acquire_prices, DeferredPriceError
from .fdic_adapter import missing_report
from fundamentals.filing_forms import PERIODIC

@pytest.mark.parametrize('form',['20-F','40-F','6-K'])
def test_foreign_and_alias(form):
    client=SimpleNamespace(get_json=lambda url:dict(cik=42,name='Issuer',tickers=['OLD'],filings={'recent':dict(form=[form],filingDate=['2026-10-01'],accessionNumber=['a'],reportDate=['2026-09-30'])}))
    assert verify(client,'NEW',42,[dict(ticker='NEW',cik_str=42)],date(2026,11,30))['active_cik']=='0000000042'
    assert form in PERIODIC
    with pytest.raises(ValueError):verify(client,'NEW',43,[dict(ticker='NEW',cik_str=42)],date(2026,11,30))

@pytest.mark.parametrize('ticker,cert',[('OZK',110),('PFBC',33539)])
def test_fdic_explicit_blocker(ticker,cert):
    with pytest.raises(ValueError,match=str(cert)):missing_report(ticker)

def test_price_retry(monkeypatch):
    from . import price_recovery
    calls=[]
    def history(**kw):
        calls.append(kw['repair'])
        if not kw['repair']:raise ValueError('Invalid OHLCV')
        return object()
    monkeypatch.setattr(price_recovery,'price_rows',lambda *a,**kw:([{'close':1}],[]))
    assert acquire_prices(SimpleNamespace(history=history),date.today(),date.today(),42)[0]
    assert calls==[False,True]

def test_empty_deferred(monkeypatch):
    from . import price_recovery
    monkeypatch.setattr(price_recovery,'price_rows',lambda *a,**kw:([],[]))
    with pytest.raises(DeferredPriceError):acquire_prices(SimpleNamespace(history=lambda **kw:None),date.today(),date.today(),42)
