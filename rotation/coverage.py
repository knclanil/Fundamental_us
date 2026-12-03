"""Display-only missing-data handling; never synthesize prices."""
import pandas as pd
from .dashboard_model import aligned, rrg

def quilt_rows(q, show_unavailable=False):
    return q if show_unavailable else q.dropna(how='all')

def shared_global_prices(raw, other, eligible):
    """Same ticker, same USD warehouse series; only fill absent dates, never overwrite."""
    cols=other.columns.intersection(list(eligible))
    return raw.combine_first(other[cols]).sort_index()

def rotation_status(price, benchmark, start, end, freq, n, lag, trail):
    price=price.loc[:end].dropna()
    benchmark=benchmark.loc[:end].dropna()
    if price.empty:return pd.DataFrame(), 'No published price observations as of date'
    if benchmark.empty:return pd.DataFrame(), 'Benchmark unavailable as of date'
    if aligned(price,benchmark).empty:return pd.DataFrame(), 'No common benchmark dates'
    z=rrg(price,benchmark,freq,n,lag)
    if z.empty:return z, f'Insufficient aligned history ({n+lag+1} frequency observations required)'
    z=z.loc[start:end].tail(trail)
    return z, 'No rotation observations in selected window' if z.empty else 'Available'
