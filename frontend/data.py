"""Bounded shared byte cache, pinned Git commit reads, integrity checks."""
import hashlib,io,json,threading,time
from collections import OrderedDict
from pathlib import Path
import requests
import pandas as pd

class Reader:
    def __init__(self,repo='',token='',local='',limit=100*1024**2):
        self.repo=repo;self.token=token;self.local=Path(local) if local else None;self.limit=limit
        self.cache=OrderedDict();self.size=0;self.hits=0;self.misses=0;self.lock=threading.RLock();self.last=None;self.checked=0;self.warning=''
    def get(self,path,ref):
        if self.local:return (self.local/path).read_bytes()
        headers={'Accept':'application/vnd.github.raw+json'}
        if self.token:headers['Authorization']='Bearer '+self.token
        r=requests.get(f'https://api.github.com/repos/{self.repo}/contents/{path}',params={'ref':ref},headers=headers,timeout=30);r.raise_for_status();return r.content
    def manifest(self):
        with self.lock:
            if self.last and time.monotonic()-self.checked<60:return self.last
            self.checked=time.monotonic()
            try:
                if self.local:ref='local'
                else:
                    headers={'Authorization':'Bearer '+self.token} if self.token else {}
                    r=requests.get(f'https://api.github.com/repos/{self.repo}/git/ref/heads/dashboard-data',headers=headers,timeout=15);r.raise_for_status();ref=r.json()['object']['sha']
                m=json.loads(self.get('manifest.json',ref))
                if m.get('schema')!=1 or not m.get('groups') or 'overview.parquet' not in m.get('files',{}):raise ValueError('Invalid dashboard manifest')
                self.last=(ref,m);self.warning=''
            except Exception as e:
                self.warning='Refresh unavailable; displaying last validated manifest.'
                if not self.last:
                    status=getattr(getattr(e,'response',None),'status_code',None)
                    reason={401:'GitHub token invalid or expired',403:'GitHub access denied or API rate limited',404:'Repository, dashboard-data branch or manifest not found; check token access and publication'}.get(status)
                    if not reason:reason='Invalid manifest' if isinstance(e,ValueError) else 'GitHub or local data retrieval failed'
                    raise RuntimeError(reason) from e
            return self.last
    def read(self,ref,m,path,columns=None,optional_columns=()):
        meta=m['files'][path];key=(meta['sha256'],meta['bytes'])
        with self.lock:
            if key in self.cache:
                self.hits+=1;b=self.cache.pop(key);self.cache[key]=b
            else:
                self.misses+=1;b=self.get(path,ref)
                if len(b)!=meta['bytes'] or hashlib.sha256(b).hexdigest()!=meta['sha256']:raise ValueError('Snapshot integrity failure')
                if len(b)<=self.limit:
                    while self.size+len(b)>self.limit:
                        _,old=self.cache.popitem(last=False);self.size-=len(old)
                    self.cache[key]=b;self.size+=len(b)
        if optional_columns:
            import pyarrow.parquet as pq
            available=set(pq.ParquetFile(io.BytesIO(b)).schema_arrow.names)
            columns=list(columns or [])+[c for c in optional_columns if c in available and c not in (columns or [])]
        return pd.read_parquet(io.BytesIO(b),columns=columns)
