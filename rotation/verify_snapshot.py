"""Read back every immutable file and validate checksums before branch publication."""
import sys
from frontend.data import Reader
from .completeness import expected

def verify(path):
    r=Reader(local=path); ref,m=r.manifest()
    for name in m['files']:
        r.read(ref,m,name)
    a=r.read(ref,m,m['instrument_audit'])
    keys=['scope','category','ticker']
    if a.duplicated(keys).any() or set(map(tuple,a[keys].values))!={(s,c,t) for s,c,t,_ in expected()}:
        raise ValueError('Incomplete instrument audit')
    print(a.groupby(['scope','category','status']).size().to_string())
    return a

if __name__=='__main__':verify(sys.argv[1])
