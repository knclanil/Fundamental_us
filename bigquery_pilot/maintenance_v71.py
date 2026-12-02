"""Conservative refresh fingerprints and resumable key audit checkpoints."""
import hashlib
import json
from datetime import datetime, timezone

MIB = 1024**2
MARKET_CAP = 1024*MIB
FINANCIAL_CAP = 2304*MIB
AUDIT_CAP = 3840*MIB


def fingerprint(payload, accessions):
    # Include model revision so a changed extraction algorithm can force reprocessing.
    return hashlib.sha256(json.dumps(['7.1', payload, accessions], sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def audit_checkpoint(store):
    name = store.dataset + '.etl_v71_audit_checkpoint'
    schema = [store.bq.SchemaField('payload', 'STRING')]
    store.client.create_table(store.bq.Table(name, schema=schema), exists_ok=True)
    rows = store.q(f'SELECT payload FROM `{name}` LIMIT 1')[0]
    state = json.loads(rows[0][0]) if rows else {}
    def save(results):
        store.client.load_table_from_json([{'payload': json.dumps(results)}], name,
            job_config=store.bq.LoadJobConfig(schema=schema, write_disposition='WRITE_TRUNCATE')).result()
    return state, save


def audit_order(names, previous):
    # Never restart at the smallest table when a budget-limited run resumes.
    return sorted(names, key=lambda n: (previous.get(n, {}).get('checked_at', ''), n))


def checked_now(rows, duplicates):
    return dict(rows=rows, duplicate_keys=duplicates, checked_at=datetime.now(timezone.utc).isoformat())


def monthly_usage(store):
    """Best-effort project job telemetry; not a billing ledger or hard quota."""
    start = datetime.now(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    total = count = unknown = today_bytes = 0
    try:
        for job in store.client.list_jobs(all_users=True, min_creation_time=start, max_results=10001):
            count += 1
            if count > 10000:
                return dict(status='TRUNCATED', observed_bytes=total, jobs=10000)
            if job.job_type == 'query':
                billed = getattr(job, 'total_bytes_billed', None)
                if billed is None: unknown += 1
                else:
                    total += billed
                    if job.created and job.created.date()==datetime.now(timezone.utc).date(): today_bytes += billed
        return dict(status='OBSERVED', observed_bytes=total, today_bytes=today_bytes, jobs=count, unknown_query_jobs=unknown)
    except Exception as exc:
        return dict(status='UNAVAILABLE', error=str(exc), observed_bytes=total, jobs=count)
