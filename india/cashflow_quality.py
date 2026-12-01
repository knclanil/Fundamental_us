"""Read-only cash bridge diagnostics; never infer missing FX or rewrite facts."""
import csv, json, argparse
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path

BASE=('Beginning Cash Position','End Cash Position','Changes In Cash')
FX='Effect Of Exchange Rate Changes'
FLOWS=('Operating Cash Flow','Investing Cash Flow','Financing Cash Flow')
METRICS=BASE+(FX,)+FLOWS

def classify(rows):
    groups=defaultdict(lambda: defaultdict(set))
    for symbol,freq,end,metric,unit,value in rows:
        if metric in METRICS: groups[symbol,freq,end,unit][metric].add(value)
    for key,g in sorted(groups.items()):
        vals={}; invalid=[]
        for m,raw in g.items():
            try:
                if len(raw)!=1: raise ValueError()
                v=Decimal(str(next(iter(raw))))
                if not v.is_finite(): raise ValueError()
                vals[m]=v
            except (ValueError,InvalidOperation): invalid.append(m)
        missing=[m for m in BASE if m not in g]
        status='NOT_EVALUABLE'; raw_delta=adjusted=movement=tol=None
        if key[-1] not in ('INR','USD'): reason='UNSUPPORTED_UNIT'
        elif invalid: reason='CONFLICT_OR_INVALID_VALUE'
        elif missing: reason='MISSING_BRIDGE_INPUT'
        else:
            b,e,c=(vals[m] for m in BASE)
            raw_delta=e-b-c
            tol=max(Decimal(1),max(abs(b),abs(e),abs(c))*Decimal('0.0001'))
            if FX in vals: adjusted=raw_delta-vals[FX]
            if all(m in vals for m in FLOWS): movement=sum(vals[m] for m in FLOWS)-c
            if abs(raw_delta)<=tol:
                status='PASS_DIAGNOSTIC'; reason='DIRECT_BRIDGE'
                if adjusted is not None and abs(adjusted)>tol: reason='DIRECT_BRIDGE_FX_TREATMENT_REVIEW'; status='REVIEW'
            elif adjusted is not None and abs(adjusted)<=tol:
                status='PASS_DIAGNOSTIC'; reason='REPORTED_FX_EXPLAINS_DELTA'
            else:
                status='REVIEW'; reason='FX_NOT_REPORTED' if adjusted is None else 'RESIDUAL_AFTER_REPORTED_FX'
        yield dict(zip(('symbol','frequency','period_end','unit'),key),status=status,reason=reason,raw_delta=raw_delta,fx=vals.get(FX),adjusted_delta=adjusted,tolerance=tol,flow_delta=movement,missing=';'.join(missing),invalid=';'.join(sorted(invalid)))

def report(rows,out):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    results=list(classify(rows))
    fields='symbol frequency period_end unit status reason raw_delta fx adjusted_delta tolerance flow_delta missing invalid'.split()
    with (out/'cashflow_quality.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(results)
    summary={'checks':len(results),'status_counts':dict(Counter(r['status'] for r in results)),'reason_counts':dict(Counter(r['reason'] for r in results)), 'limitations':['Reporting scope and period compatibility not independently verified','Missing FX is not assumed zero','Flow delta is diagnostic only; absent components are not imputed']}
    (out/'cashflow_quality_summary.json').write_text(json.dumps(summary,indent=2));return summary

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('inputs');p.add_argument('--out',default='audit-evidence');a=p.parse_args()
    with open(a.inputs,newline='') as f: print(json.dumps(report((tuple(r[k] for k in ('symbol','frequency','period_end','metric','unit','native_value')) for r in csv.DictReader(f)),a.out)))
