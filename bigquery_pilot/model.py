import hashlib, json, math
from datetime import date
from decimal import Decimal, InvalidOperation
from fundamentals.normalize import normalize, INSTANT, UNITS
from .expanded import expand, CATALOG, INSTANT as EXTRA_INSTANT

CIK=320193
TICKER='AAPL'
def key(*parts):
    return hashlib.sha256(json.dumps(parts,sort_keys=True,default=str,separators=(',',':')).encode()).hexdigest()

DIAGNOSTICS = {"is_balance_sheet_reconciled", "scale_error", "reconciliation_residual", "liabilities_derivation_candidate"}

def financial_rows(payload, today, diagnostics=None, recovery=None, expanded=False):
    if int(payload['cik']) != CIK: raise ValueError('Unexpected CIK')
    facts={}; periods={}; links={}; metrics={}; sources={}
    normalized=normalize(payload,years=5,today=today)
    if expanded:
        evidence=expand(payload,normalized,today)
        if recovery is not None: recovery.extend(evidence)
    for r in normalized:
        p=key(CIK,r['period_type'],r['period_end'])
        periods[p]=dict(period_id=p,company_id=CIK,period_type=r['period_type'],period_end=r['period_end'],fiscal_year=r['fiscal_year'],fiscal_period=r['fiscal_period'])
        for m,v in r['metrics'].items():
            if m in DIAGNOSTICS:
                if diagnostics is not None:
                    diagnostics.append(dict(period_id=p, period_end=r['period_end'], period_type=r['period_type'], metric=m, value=v))
                continue
            if v is None or m=='free_cash_flow': continue
            context=f'{m} ({r["period_type"]} {r["period_end"]})'
            if isinstance(v,bool): raise ValueError(f'Unexpected boolean financial value: {context}')
            try:
                d=Decimal(str(v))
            except (InvalidOperation, ValueError, TypeError) as exc:
                raise ValueError(f'Invalid financial value: {context}; type={type(v).__name__}') from exc
            if not d.is_finite(): raise ValueError(f'Nonfinite financial value: {context}')
            mid=key(m); metrics[mid]=dict(metric_id=mid,name=m,unit=UNITS.get(m,CATALOG.get(m,(None,None,'USD'))[2]),instant=m in INSTANT or m in EXTRA_INSTANT)
            # Instant observations shared across annual and quarterly periods.
            fid=key(CIK,mid,r['period_end'],'instant' if m in INSTANT or m in EXTRA_INSTANT else r['period_type'],str(d.normalize()))
            facts[fid]=dict(fact_id=fid,company_id=CIK,metric_id=mid,period_end=r['period_end'],value=str(d))
            lid=key(p,mid); links[lid]=dict(link_id=lid,period_id=p,metric_id=mid,fact_id=fid)
            src=r.get('metric_sources',{}).get(m)
            if src and src.get('method')=='fiscal_year_end_snapshot':
                src=src.get('annual')
            if src:
                sid=key(fid,src); sources[sid]=dict(source_ref_id=sid,fact_id=fid,provenance=json.dumps(src,sort_keys=True,default=str))
    return dict(dm_metric=list(metrics.values()),dm_period=list(periods.values()),ft_financials=list(facts.values()),ft_period_fact=list(links.values()),ft_source_reference=list(sources.values()))

def price_rows(frame,start,end):
    prices={}; actions={}
    for ts,r in frame.iterrows():
        day=ts.date()
        if not start<=day<=end: continue
        o,h,l,c,a=[round(float(r[k]), 6) for k in ('Open','High','Low','Close','Adj Close')]
        v=float(r['Volume'])
        if not all(math.isfinite(x) and x>0 for x in (o,h,l,c,a)) or not math.isfinite(v) or v<0 or v!=int(v) or l>min(o,c) or h<max(o,c): raise ValueError(f'Invalid OHLCV {day}')
        ds=day.isoformat(); prices[ds]=dict(instrument_id=CIK,trading_date=ds,open=o,high=h,low=l,close=c,adjusted_close=a,volume=int(v))
        for col,kind in [('Dividends','dividend'),('Stock Splits','split')]:
            val=float(r.get(col,0))
            if val and math.isfinite(val):
                aid=key(CIK,ds,kind); actions[aid]=dict(event_id=aid,instrument_id=CIK,event_date=ds,kind=kind,value=val)
    return list(prices.values()),list(actions.values())
