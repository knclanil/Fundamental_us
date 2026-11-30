"""Refetch complete vendor-normalized history; never double-adjust Yahoo OHLC."""
from .model import price_rows

class DeferredPriceError(ValueError):
    pass

def acquire_prices(stock,start,end,cik):
    error=None
    for repair in (False,True):
        try:
            frame=stock.history(start=str(start),end=str(end),auto_adjust=False,actions=True,raise_errors=True,repair=repair)
            prices,actions=price_rows(frame,start,end,cik=cik)
            if not prices: raise ValueError('Empty historical prices')
            return prices,actions
        except Exception as exc:
            error=exc
    raise DeferredPriceError(str(error)) from error
