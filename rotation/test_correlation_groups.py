import numpy as np
import pandas as pd
from rotation.correlation_groups import groups

def test_groups():
    a=np.full((400,400),.1)
    for i in range(0,400,50):a[i:i+50,i:i+50]=.9
    np.fill_diagonal(a,1)
    m=pd.DataFrame(a);g=groups(m)
    assert len(g)==400 and g.nunique()==8
    for _,ids in g.groupby(g):assert m.loc[ids.index,ids.index].min().min()>=.8

def test_missing_and_inverse():
    m=pd.DataFrame([[1,.9,np.nan,-.9],[.9,1,.9,-.9],[np.nan,.9,1,-.9],[-.9,-.9,-.9,1]])
    g=groups(m);assert g.str.startswith('Group ').sum()==2
    m.iloc[3,3]=np.nan;assert groups(m).iloc[3]=='Unavailable'
