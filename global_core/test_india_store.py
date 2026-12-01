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
