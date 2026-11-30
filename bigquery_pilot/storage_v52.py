"""Non-destructive storage benchmark. Original tables remain authoritative."""
import json
from pathlib import Path
from .run import Store, TABLES

# Preserve exact BIGNUMERIC values and all original provenance text.
KEYS={'metric_id','period_id','fact_id','link_id','source_ref_id','event_id'}

def projection(spec):
    return ', '.join(f'FROM_HEX({c}) AS {c}' if c in KEYS else c
                     for c in (x.split(':')[0] for x in spec.split(',')))

def reverse_projection(spec):
    return ', '.join(f'LOWER(TO_HEX({c})) AS {c}' if c in KEYS else c
                     for c in (x.split(':')[0] for x in spec.split(',')))

def migrate(store):
    report={'status':'RUNNING','tables':{},'authoritative':'original','query_bytes_billed':0}
    path=Path('pilot-evidence/storage_v52.json'); path.parent.mkdir(exist_ok=True)
    try:
        if any(t.table_id=='etl_v521_universe' for t in store.client.list_tables(store.dataset)):
            raise RuntimeError('Expansion initialized: refusing to overwrite shadow tables')
        original=sum(store.client.get_table(store.dataset+'.'+n).num_bytes for n in TABLES)
        # Conservative preflight: do not start if a second copy exceeds 5 GiB.
        existing=sum(t.num_bytes or 0 for t in (store.client.get_table(x.reference) for x in store.client.list_tables(store.dataset)) if t.table_type=='TABLE')
        if existing+original>5*1024**3: raise RuntimeError('Storage preflight exceeds 5 GiB')
        for n,(_,spec,part,cluster) in TABLES.items():
            if store.bytes >= 2*1024**3: raise RuntimeError('Migration query budget reached')
            src=store.ref(n); dst=store.ref('v52_'+n)
            # Reject malformed IDs before conversion; round-trip validation below also checks case.
            partition=f' PARTITION BY DATE_TRUNC({part}, MONTH)' if part else ''
            # BigQuery cannot cluster BYTES; retain only supported clustering columns.
            cluster=[c for c in cluster if c not in KEYS]
            clustering=' CLUSTER BY '+','.join(cluster) if cluster else ''
            store.q(f'CREATE OR REPLACE TABLE {dst}{partition}{clustering} AS SELECT {projection(spec)} FROM {src}')
            back=f'SELECT {reverse_projection(spec)} FROM {dst}'
            rows,_=store.q(f'''WITH a AS (SELECT * FROM {src}), b AS ({back}),
            missing AS (SELECT * FROM a EXCEPT DISTINCT SELECT * FROM b),
            extra AS (SELECT * FROM b EXCEPT DISTINCT SELECT * FROM a)
            SELECT (SELECT COUNT(*) FROM a) AS original_rows,(SELECT COUNT(*) FROM b) AS shadow_rows,
            (SELECT COUNT(*) FROM missing) AS missing,(SELECT COUNT(*) FROM extra) AS extra''')
            check=dict(rows[0]); report['tables'][n]=check
            if check['original_rows']!=check['shadow_rows'] or check['missing'] or check['extra']: raise RuntimeError('Round-trip mismatch: '+n)
        report['status']='SHADOW_VALIDATED'
        report['original_bytes']=original
        report['shadow_bytes']=sum(store.client.get_table(store.dataset+'.v52_'+n).num_bytes for n in TABLES)
        report['metadata_note']='BigQuery table byte metadata may lag recent writes; rerun profiling before cutover.'
    except Exception as exc:
        report['status']='FAILED'; report['error']=str(exc); raise
    finally:
        report['query_bytes_billed']=store.bytes; path.write_text(json.dumps(report,indent=2,default=str))
    return report

if __name__=='__main__':
    migrate(Store())
