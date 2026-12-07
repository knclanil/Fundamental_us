import json
from pathlib import Path
import pandas as pd
from .dashboard_model import INDIA_SIZE_FACTORS, universe
from .knowledge import extract
from .flow_dashboard import mapping
from .exposure import exposure

def test_size_registry():
    rows=json.loads((Path(__file__).parents[1]/'india/india_index_sources.json').read_text())
    sizes=[r for r in rows if r['code'] in INDIA_SIZE_FACTORS]
    assert len(sizes)==3 and sum(r['expected'] for r in sizes)==500
    assert all(r['category']=='BENCHMARK' for r in sizes)
    assert set(INDIA_SIZE_FACTORS)<=universe('India','factor').keys()
    assert set(INDIA_SIZE_FACTORS)<=universe('India','asset').keys()

def test_size_memberships(tmp_path):
    codes=list(INDIA_SIZE_FACTORS)
    class Store:
        def ref(self,n):return n
        def q(self,sql):
            if 'index_name' not in sql:raise RuntimeError('no prices')
            assert all(c in sql for c in codes)
            return [dict(isin=i,symbol=i,name=i,industry='Textiles',index_code=c,index_name=INDIA_SIZE_FACTORS[c],category='FACTOR') for i,c in [('A',codes[0]),('B',codes[1]),('C',codes[2]),('C',codes[0])]],None
    result=extract(Store(),tmp_path,india_only=True)
    assert result['india_membership']==2
    m=pd.read_csv(tmp_path/'kg_india_membership.csv.gz')
    assert set(m.symbol)=={'A','B'}
    pct,totals,counts=exposure(mapping(m,'India'),'sector')
    assert counts.loc['Textiles'].sum()==2
    assert pct.loc['Textiles'].sum()==100
    assert json.loads((tmp_path/'india_size_coverage.json').read_text())['conflicting_isins']==['C']
