"""Resolve published benchmark histories without substituting unrelated securities."""
import pandas as pd
from rotation.dashboard_model import universe, INDIA_SIZE_FACTORS

USA_SIZE={'SPY':'Large Cap — S&P 500','IJH':'Mid Cap — S&P MidCap 400','IWM':'Small Cap — Russell 2000'}

def registry(scope,kind):
    out=universe(scope,kind).copy()
    if kind=='factor' and scope=='USA':out.update(USA_SIZE)
    return out

def load_benchmarks(reader,ref,manifest,scope,kind):
    names=registry(scope,kind); frames=[]; found=set()
    for category in [kind]+(['benchmark','asset'] if kind=='factor' and scope=='India' else ['asset'] if kind=='factor' and scope=='USA' else []):
        allowed=set(names)-found
        if category!=kind:allowed &= set(INDIA_SIZE_FACTORS if scope=='India' else USA_SIZE)
        parts=[]
        for path in sorted(manifest['files']):
            if path.startswith(f'{scope}/{category}/daily-'):
                d=reader.read(ref,manifest,path,columns=['ticker','date','price']);parts.append(d[d.ticker.isin(allowed)])
        if parts:
            d=pd.concat(parts,ignore_index=True); valid=pd.to_numeric(d.price,errors='coerce').gt(0)
            good=set(d.loc[valid,'ticker']);frames.append(d[d.ticker.isin(good)]);found.update(good)
    return (pd.concat(frames,ignore_index=True) if frames else pd.DataFrame(columns=['ticker','date','price'])),names
