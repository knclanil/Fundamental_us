from terminal_data import mock,BENCH
from terminal_charts import metrics,graph,rotation,correlation

def test_terminal():
    p,n,e,h,c,v=mock('India');assert len(h)==750;assert all(a in n and b in n for a,b in e);r,x=metrics(p,BENCH['India'],'3M');assert x[BENCH['India']]==0
    assert len(graph(n,e,x,h[0]).data)>2
    keys=[k for k in n if n[k]=='Sector'][:3];assert len(rotation(p,BENCH['India'],keys).data)==3;assert correlation(p,keys,30).data[0].z.shape==(3,3)
