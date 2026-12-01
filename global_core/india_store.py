"""BigQuery durable table generations; SQLite is disposable acquisition workspace."""
import base64, hashlib, json, os, re, sqlite3, tempfile, uuid
from pathlib import Path


def ident(s):
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', s):
        raise ValueError(f'Unsafe identifier: {s}')
    return '"'+s+'"'


def canonical(row):
    return json.dumps([{'blob':base64.b64encode(v).decode()} if isinstance(v,bytes) else v for v in row],ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()


def inventory(db):
    return db.execute("SELECT type,name,sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' AND sql IS NOT NULL ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 ELSE 2 END,name").fetchall()


def columns(db,name):
    return db.execute('PRAGMA table_info('+ident(name)+')').fetchall()


def digest(rows):
    # Order-independent multiset fingerprint, retaining duplicate multiplicity.
    hashes=sorted(hashlib.sha256(canonical(r)).digest() for r in rows)
    return dict(count=len(hashes),sha256=hashlib.sha256(b''.join(hashes)).hexdigest())


def export_remote(remote,db,page=500):
    objects=remote.run("SELECT type,name,sql FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' AND sql IS NOT NULL ORDER BY CASE type WHEN 'table' THEN 0 WHEN 'index' THEN 1 ELSE 2 END,name")
    for typ,name,ddl in objects:
        if typ=='table': db.execute(ddl)
    for typ,name,ddl in objects:
        if typ!='table': continue
        cols=columns(db,name); keys=[c[1] for c in sorted(cols,key=lambda c:c[5]) if c[5]]
        if not keys: raise RuntimeError('No primary key: '+name)
        keysql=','.join(map(ident,keys)); positions=[next(i for i,c in enumerate(cols) if c[1]==k) for k in keys]
        last=None
        while True:
            where='' if last is None else ' WHERE ('+keysql+') > ('+','.join('?' for _ in keys)+')'
            rows=remote.run('SELECT * FROM '+ident(name)+where+' ORDER BY '+keysql+' LIMIT '+str(page),last or ())
            if not rows: break
            db.executemany('INSERT INTO '+ident(name)+' VALUES ('+','.join('?' for _ in cols)+')',rows)
            last=tuple(rows[-1][i] for i in positions)
            if any(v is None for v in last): raise RuntimeError('NULL pagination key')
            if len(rows)<page: break
        expected=remote.run('SELECT COUNT(*) FROM '+ident(name))[0][0]
        if db.execute('SELECT COUNT(*) FROM '+ident(name)).fetchone()[0]!=expected: raise RuntimeError('Export count mismatch: '+name)
    for typ,name,ddl in objects:
        if typ!='table': db.execute(ddl)
    db.commit(); validate(db)


def validate(db):
    if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok': raise RuntimeError('SQLite integrity failure')
    violations=db.execute('PRAGMA foreign_key_check').fetchmany(5)
    if violations: raise RuntimeError('Foreign key violations: '+str(violations))


class Warehouse:
    def __init__(self):
        from google.cloud import bigquery as bq
        from google.api_core.exceptions import NotFound
        self.bq=bq; self.notfound=NotFound
        self.client=bq.Client(project=os.environ['GCP_PROJECT_ID'],location=os.environ['BIGQUERY_LOCATION'])
        self.dataset=self.client.project+'.'+os.environ['BIGQUERY_DATASET']
        if os.getenv('INDIA_BIGQUERY_DATASET') not in (None, '', os.environ['BIGQUERY_DATASET']):
            raise RuntimeError('Remove obsolete INDIA_BIGQUERY_DATASET override')
        ds=self.client.get_dataset(self.dataset)
        if ds.location.lower()!=os.environ['BIGQUERY_LOCATION'].lower() or ds.default_table_expiration_ms or ds.default_partition_expiration_ms: raise RuntimeError('Invalid India dataset configuration')
        self.pointer=self.dataset+'.ind_migration_manifest'

    def owned(self,target,name=None):
        prefix=self.dataset+'.ind_g_'
        if not isinstance(target,str) or not target.startswith(prefix): return False
        match=re.fullmatch(r'[0-9a-f]{16}_([A-Za-z_][A-Za-z0-9_]*)',target[len(prefix):])
        return bool(match and (name is None or match.group(1)==name))

    def check_state(self,state):
        if state.get('namespace')!='ind_v101': raise RuntimeError('Invalid India manifest namespace')
        for name,entry in state['tables'].items():
            if not self.owned(entry['target'],name): raise RuntimeError('Foreign table in India manifest')
        if any(not self.owned(t) for t in state.get('retired',[])): raise RuntimeError('Foreign retired table in India manifest')

    def manifest(self):
        try: table=self.client.get_table(self.pointer)
        except self.notfound: return None
        rows=list(self.client.list_rows(table))
        if len(rows)!=1: raise RuntimeError('Invalid manifest')
        state=json.loads(rows[0]['payload']); self.check_state(state); return state

    def schema(self,cols):
        types={'INTEGER':'INT64','TEXT':'STRING','BLOB':'BYTES','REAL':'FLOAT64'}
        return [self.bq.SchemaField(c[1],types[c[2].upper()]) for c in cols]

    def guard(self):
        total=0
        for ds in (self.dataset,):
            for t in self.client.list_tables(ds):
                if t.table_type=='TABLE': total+=self.client.get_table(t.reference).num_bytes or 0
        if total>=int(4.5*1024**3): raise RuntimeError('Combined storage guard')

    def publish(self,db,previous=None,next_phase=0):
        if previous is not None: self.check_state(previous)
        validate(db); self.guard(); generation=uuid.uuid4().hex[:16]
        state={'namespace':'ind_v101','generation':generation,'next_phase':next_phase,'objects':inventory(db),'tables':{},'retired':[]}
        created=[]
        try:
            for typ,name,ddl in state['objects']:
                if typ!='table': continue
                cols=columns(db,name); names=[c[1] for c in cols]
                stats=digest(db.execute('SELECT * FROM '+ident(name)))
                old=(previous or {}).get('tables',{}).get(name)
                if old and old['stats']==stats and old['columns']==names:
                    state['tables'][name]=old; continue
                target=self.dataset+'.ind_g_'+generation+'_'+name
                schema=self.schema(cols); self.client.create_table(self.bq.Table(target,schema=schema)); created.append(target)
                with tempfile.TemporaryFile(mode='w+b') as f:
                    for row in db.execute('SELECT * FROM '+ident(name)):
                        f.write((json.dumps(dict(zip(names,[base64.b64encode(v).decode() if isinstance(v,bytes) else v for v in row])),allow_nan=False)+'\n').encode())
                    f.seek(0)
                    if stats['count']:
                        self.client.load_table_from_file(f,target,job_config=self.bq.LoadJobConfig(schema=schema,source_format='NEWLINE_DELIMITED_JSON',write_disposition='WRITE_EMPTY')).result()
                actual=digest(tuple(r[n] for n in names) for r in self.client.list_rows(self.client.get_table(target)))
                if actual!=stats: raise RuntimeError('BigQuery roundtrip mismatch: '+name)
                state['tables'][name]={'target':target,'columns':names,'stats':stats}
                self.guard()
            # Retain one previous generation of replaced tables for recovery.
            active={v['target'] for v in state['tables'].values()}
            state['retired']=[v['target'] for v in (previous or {}).get('tables',{}).values() if v['target'] not in active]
            # Commit pointer last. Do not delete staged tables on ambiguous commit failure.
            schema=[self.bq.SchemaField('payload','STRING')]
            self.client.load_table_from_json([{'payload':json.dumps(state)}],self.pointer,job_config=self.bq.LoadJobConfig(schema=schema,write_disposition='WRITE_TRUNCATE')).result()
        except Exception:
            # Retain orphan stages for inspection; never delete potentially committed data.
            raise
        if self.manifest()!=state:
            # JSON roundtrip converts tuples to lists.
            if self.manifest()!=json.loads(json.dumps(state)): raise RuntimeError('Manifest verification failed')
        for target in (previous or {}).get('retired',[]):
            if target not in active and target not in state['retired'] and self.owned(target):
                self.client.delete_table(target,not_found_ok=True)
        return state

    def restore(self,db,state):
        self.check_state(state)
        for typ,name,ddl in state['objects']:
            if typ=='table': db.execute(ddl)
        for name,entry in state['tables'].items():
            names=entry['columns']; rows=(tuple(r[n] for n in names) for r in self.client.list_rows(self.client.get_table(entry['target'])))
            db.executemany('INSERT INTO '+ident(name)+' VALUES ('+','.join('?' for _ in names)+')',rows)
            if digest(db.execute('SELECT * FROM '+ident(name)))!=entry['stats']: raise RuntimeError('Restore mismatch: '+name)
        for typ,name,ddl in state['objects']:
            if typ!='table': db.execute(ddl)
        db.commit(); validate(db)
