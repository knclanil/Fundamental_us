from .maintenance_v71 import fingerprint, audit_order, MARKET_CAP, FINANCIAL_CAP, AUDIT_CAP, MIB, monthly_usage
from types import SimpleNamespace


def test_fingerprint_stable_and_sensitive():
    assert fingerprint({'b':2,'a':1},{}) == fingerprint({'a':1,'b':2},{})
    assert fingerprint({'a':1},{}) != fingerprint({'a':2},{})
    assert fingerprint({'a':1},{'x':[1]}) != fingerprint({'a':1},{'x':[2]})


def test_phase_reserve():
    assert MARKET_CAP < FINANCIAL_CAP < AUDIT_CAP < 4096*MIB
    assert AUDIT_CAP-FINANCIAL_CAP == 1536*MIB


def test_audit_rotation():
    assert audit_order(['a','b','c'],{'a':{'checked_at':'2026-12-01'},'b':{'checked_at':'2026-11-01'}})==['c','b','a']


def test_monthly_usage_permission_failure():
    def fail(**kw): raise PermissionError('jobs.listAll')
    assert monthly_usage(SimpleNamespace(client=SimpleNamespace(list_jobs=fail)))['status']=='UNAVAILABLE'


def test_monthly_usage_counts_query_only():
    jobs=[SimpleNamespace(job_type='query',total_bytes_billed=20),SimpleNamespace(job_type='load')]
    assert monthly_usage(SimpleNamespace(client=SimpleNamespace(list_jobs=lambda **kw:jobs)))['observed_bytes']==20
