from types import SimpleNamespace as NS
import pytest
from bigquery_pilot.expansion import ExpansionStore, QueryBudgetReached, TABLES


def test_atomic_preflight_and_cleanup():
    store=ExpansionStore.__new__(ExpansionStore)
    store.dataset='p.d';store.bytes=0;store.run_budget=100*1024**2
    store.bq=NS(SchemaField=lambda *a:a,Table=lambda *a,**k:NS(),LoadJobConfig=lambda **k:k,QueryJobConfig=lambda **k:k)
    deleted=[]; executed=[]
    store.client=NS(create_table=lambda t:None,load_table_from_json=lambda *a,**k:NS(result=lambda:None),delete_table=lambda n,**k:deleted.append(n),query=lambda *a,**k:NS(total_bytes_processed=80*1024**2))
    store.q=executed.append
    data={n:[] for n in TABLES};data['dm_company']=[dict(company_id=1,name='Example')]
    with pytest.raises(QueryBudgetReached):store.merge_batch_atomic(data)
    assert len(deleted)==1 and not executed
    store.run_budget=200*1024**2
    store.merge_batch_atomic(data)
    assert len(deleted)==2 and len(executed)==1
    assert executed[0].startswith('BEGIN TRANSACTION;') and executed[0].endswith('COMMIT TRANSACTION;')
