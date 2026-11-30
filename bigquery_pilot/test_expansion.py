from .expansion import binary_row,candidates
import base64

def test_binary_lossless():
    h='ab'*32
    assert base64.b64decode(binary_row({'fact_id':h,'value':'1.123456789012345'})['fact_id']).hex()==h
    assert binary_row({'value':'1.123456789012345'})['value']=='1.123456789012345'

def test_exchange_filter():
    assert candidates({'fields':['cik','ticker','exchange'],'data':[[1,'A','NYSE'],[2,'B','OTC']]})=={'A':1}


def test_count_result_is_scalar_and_json_serializable():
    import json
    from .expansion import count_result
    class Row:
        def __init__(self, value): self.value = value
        def __getitem__(self, index):
            assert index == 0
            return self.value
    for n in (0, 250):
        remaining = count_result(([Row(n)], None))
        assert remaining == n
        assert bool(remaining) == bool(n)
        assert json.loads(json.dumps({'ranking_remaining': remaining})) == {'ranking_remaining': n}


def test_etf_snapshot_and_dedup():
    from .etf_universe import load_holdings,select_members
    from datetime import date
    rows,source,error=load_holdings(date(2026,11,25))
    assert len(rows)==2970 and source=='BUNDLED' and error is None
    sample=[dict(ticker=t,location='United States',in_IWV=i,in_IWB=1,in_IWM=0,etf_count=1+i,holdings_as_of='2026-11-24') for t,i in [('ABC-A',0),('ABC-B',1),('UNKNOWN',1)]]
    members,unmatched=select_members(sample,{'ABC.A':1,'ABC.B':1})
    assert len(members)==1 and members[0]['ticker']=='ABC.B'
    assert members[0]['share_classes']==['ABC.A','ABC.B'] and unmatched==['UNKNOWN']


def test_remaining_budget_and_graceful_signal():
    from .expansion import ExpansionStore, QueryBudgetReached
    from types import SimpleNamespace
    import pytest
    mib=1024**2
    store=ExpansionStore.__new__(ExpansionStore)
    store.bytes=3748*mib
    caps=[]
    def query(sql,job_config):
        caps.append(job_config.maximum_bytes_billed)
        return SimpleNamespace(result=lambda: [],total_bytes_billed=100*mib,num_dml_affected_rows=0)
    store.bq=SimpleNamespace(QueryJobConfig=lambda **kw:SimpleNamespace(**kw))
    store.client=SimpleNamespace(query=query)
    store.q('SELECT 1')
    assert caps==[348*mib] and store.bytes==3848*mib
    store.bytes=4088*mib
    with pytest.raises(QueryBudgetReached):store.q('SELECT 1')
    assert len(caps)==1


def test_large_merge_and_billed_limit():
    from .expansion import ExpansionStore, QueryBudgetReached
    from types import SimpleNamespace
    import pytest
    mib=1024**2
    store=ExpansionStore.__new__(ExpansionStore)
    store.bytes=100*mib
    store.bq=SimpleNamespace(QueryJobConfig=lambda **kw:SimpleNamespace(**kw))
    def query(sql,job_config):
        assert job_config.maximum_bytes_billed>=522*mib
        return SimpleNamespace(result=lambda: [],total_bytes_billed=522*mib,num_dml_affected_rows=1)
    store.client=SimpleNamespace(query=query)
    assert store.q('MERGE target')[1]==1
    assert store.bytes==622*mib
    def fail():
        raise ValueError('Query exceeded limit for bytes billed: 536870912. 547356672 or higher required.')
    store.client.query=lambda *a,**kw:SimpleNamespace(result=fail,total_bytes_billed=0)
    with pytest.raises(QueryBudgetReached):store.q('MERGE target')
    assert store.bytes==622*mib
    def unrelated():raise ValueError('invalid SQL')
    store.client.query=lambda *a,**kw:SimpleNamespace(result=unrelated,total_bytes_billed=0)
    with pytest.raises(ValueError,match='invalid SQL'):store.q('MERGE target')
