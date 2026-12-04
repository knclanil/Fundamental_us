import json
from .knowledge import extract

class Store:
    def ref(self,n):return n
    def q(self,sql):
        if 'WITH events' in sql:
            assert 'ft_classification_event' not in sql
            return [dict(isin='INE1',symbol='ABC',index_code='METAL',category='SECTOR')],None
        raise RuntimeError('price query failed')

def test_independent_extraction(tmp_path):
    report=extract(Store(),tmp_path,india_only=True)
    assert report['india_membership']==1
    assert report['india_holding_prices']=='price query failed'
    assert (tmp_path/'kg_india_membership.csv.gz').exists()
    assert not (tmp_path/'kg_india_holding_prices.csv.gz').exists()
    assert json.loads((tmp_path/'holdings_extraction.json').read_text())==report

def test_failed_repeat_preserves_membership(tmp_path):
    extract(Store(),tmp_path,india_only=True)
    target=tmp_path/'kg_india_membership.csv.gz'
    original=target.read_bytes()
    class FailedStore(Store):
        def q(self,sql):raise RuntimeError('budget exhausted')
    report=extract(FailedStore(),tmp_path,india_only=True)
    assert report['india_membership']=='budget exhausted'
    assert target.read_bytes()==original
