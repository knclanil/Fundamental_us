import sqlite3
import pytest
from .india_store import export_remote, digest, validate, ident

class Remote:
    def __init__(self,db): self.db=db
    def run(self,sql,args=()): return self.db.execute(sql,args).fetchall()

def test_export_composite_keys_blobs_and_precision():
    source=sqlite3.connect(':memory:'); target=sqlite3.connect(':memory:')
    source.executescript('CREATE TABLE a(id INTEGER PRIMARY KEY, v TEXT, b BLOB); CREATE TABLE b(a INTEGER REFERENCES a(id), k TEXT, PRIMARY KEY(a,k)) WITHOUT ROWID; CREATE VIEW v AS SELECT * FROM a;')
    source.executemany('INSERT INTO a VALUES(?,?,?)',[(1,'12345678901234567890.123456',b'\x00\xff'),(2,None,b''),(3,'0',None)])
    source.executemany('INSERT INTO b VALUES(?,?)',[(1,'x'),(1,'y'),(2,'x'),(3,'z')])
    export_remote(Remote(source),target,page=2)
    for name in ['a','b','v']:
        assert digest(source.execute('SELECT * FROM '+name))==digest(target.execute('SELECT * FROM '+name))

def test_digest_detects_duplicates_and_type_changes():
    assert digest([(1,),(2,)])==digest([(2,),(1,)])
    assert digest([(1,)])!=digest([(1,),(1,)])
    assert digest([(1,)])!=digest([('1',)])

def test_foreign_key_failure():
    db=sqlite3.connect(':memory:'); db.executescript('CREATE TABLE a(id INTEGER PRIMARY KEY); CREATE TABLE b(id INTEGER REFERENCES a(id)); INSERT INTO b VALUES(1);')
    with pytest.raises(RuntimeError,match='Foreign key'): validate(db)

def test_unsafe_identifier():
    with pytest.raises(ValueError): ident('a;DROP TABLE a')

from .india_store import Warehouse
from types import SimpleNamespace

def test_shared_namespace_rejects_us_and_foreign_targets():
    w=Warehouse.__new__(Warehouse); w.dataset='p.fundamental_us'
    good=w.dataset+'.ind_g_0123456789abcdef_dm_company'
    assert w.owned(good,'dm_company')
    for bad in ['p.fundamental_us.v52_dm_company','p.fundamental_us.g_0123456789abcdef_dm_company','p.other.ind_g_0123456789abcdef_dm_company',good+';']:
        assert not w.owned(bad)
        with pytest.raises(RuntimeError): w.check_state({'namespace':'ind_v101','tables':{},'retired':[bad]})
    with pytest.raises(RuntimeError): w.check_state({'namespace':'ind_v101','tables':{'ft_financials':{'target':good}}})
    w.check_state({'namespace':'ind_v101','tables':{'dm_company':{'target':good}}})

def test_shared_storage_counted_once():
    w=Warehouse.__new__(Warehouse); w.dataset='p.fundamental_us'; calls=[]
    def tables(ds):
        calls.append(ds); return [SimpleNamespace(table_type='TABLE',reference='us'),SimpleNamespace(table_type='TABLE',reference='ind')]
    w.client=SimpleNamespace(list_tables=tables,get_table=lambda ref: SimpleNamespace(num_bytes=2*1024**3))
    w.guard(); assert calls==[w.dataset]
    w.client.get_table=lambda ref: SimpleNamespace(num_bytes=3*1024**3)
    with pytest.raises(RuntimeError,match='storage guard'): w.guard()
