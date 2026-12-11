import numpy as np
import pandas as pd
from rotation.correlation_tree import forest,positions

def test_tree():
    m=pd.DataFrame([[1,.9,.8,np.nan],[.9,1,.7,np.nan],[.8,.7,1,np.nan],[np.nan]*4],index=list('abcd'),columns=list('abcd'))
    edges,pairs=forest(m,{'a':'IT','b':'IT','c':'Staples'})
    assert edges==[('a','b',.9),('a','c',.8)]
    assert len(pairs)==3 and len(positions(list(m.index),edges))==4
    edges,pairs=forest(m,{'a':'IT','b':'IT','c':'Staples'},'Across sectors')
    assert len(edges)==len(pairs)==2

def test_400():
    names=list(map(str,range(400)));m=pd.DataFrame(np.full((400,400),.8),index=names,columns=names)
    edges,pairs=forest(m,{})
    assert len(edges)==399 and len(pairs)==79800
