from datetime import date
from .daily_price_refresh import plan, refresh


def test_priority_and_identity():
    target=date(2026,12,9)
    rows=[(1,'A','USD',target),(2,'B','USD',None),(3,'C','USD',date(2026,12,1)),(4,'D','USD',None),(5,'D','USD',None)]
    pending,ambiguous=plan(rows,target)
    assert [r[1] for r in pending]==['B','C']
    assert ambiguous==['D','D']


def test_commit_only_valid_target(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);target=date(2026,12,9)
    class Store:
        bytes=0
        def ref(self,n):return n
        def q(self,q):return [(1,'A','USD',None),(2,'B','USD',None)],None
        def storage_guard(self):pass
        def merge_batch_atomic(self,data):self.data=data
    store=Store()
    def fetch(ticker,start,end,instrument):
        return ([dict(instrument_id=instrument,trading_date=str(target if ticker=='A' else start))],[])
    report=refresh(store,target,fetch)
    assert report['updated']==['A'] and report['stale_remaining']==1
    assert len(store.data['ft_daily_price'])==1
