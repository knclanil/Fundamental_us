import json,hashlib
import pandas as pd
import pytest
from rotation.publish import build
from frontend.data import Reader

def test_missing_market(tmp_path):
    p=tmp_path/'x.csv';pd.DataFrame([dict(scope='USA',category='asset',ticker='VTI',date='2026-01-01')]).to_csv(p,index=False)
    with pytest.raises(ValueError,match='Missing market'):build(p,tmp_path/'out')

def test_cache_integrity(tmp_path):
    p=tmp_path/'x';p.write_bytes(b'bad');r=Reader(local=str(tmp_path));m={'generation':'a','files':{'x':{'bytes':3,'sha256':'wrong'}}}
    with pytest.raises(ValueError,match='integrity'):r.read('local',m,'x')

def test_parquet_roundtrip(tmp_path):
    pytest.importorskip('pyarrow')
    p=tmp_path/'x.csv';pd.DataFrame([dict(scope=s,category='asset',ticker=b,date='2026-01-01',benchmark=b) for s,b in [('USA','VTI'),('Global','ACWI'),('India','NIFTY_500')]]).to_csv(p,index=False)
    out=tmp_path/'out';m=build(p,out);r=Reader(local=str(out));ref,m=r.manifest();assert len(r.read(ref,m,'overview.parquet'))==3

def test_startup_diagnostics(tmp_path):
    r=Reader(local=str(tmp_path))
    with pytest.raises(RuntimeError,match='retrieval failed'):r.manifest()
    (tmp_path/'manifest.json').write_text('{}')
    with pytest.raises(RuntimeError,match='Invalid manifest'):r.manifest()

def test_content_cache_reused_across_generations(tmp_path):
    p=tmp_path/'x';p.write_bytes(b'abc');r=Reader(local=str(tmp_path))
    meta={'bytes':3,'sha256':hashlib.sha256(b'abc').hexdigest()}
    from unittest.mock import patch
    with patch('frontend.data.pd.read_parquet',return_value=pd.DataFrame()):
        r.read('local',{'generation':'a','files':{'x':meta}},'x')
        p.unlink()
        r.read('local',{'generation':'b','files':{'y':meta}},'y')
    assert r.hits==1 and r.misses==1
