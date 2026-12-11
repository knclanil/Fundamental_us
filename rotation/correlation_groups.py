"""Threshold complete-link groups; missing pairs never qualify."""
import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import linkage, fcluster
from scipy.spatial.distance import squareform


def groups(m, threshold=.8):
    names=list(m.index); a=m.to_numpy(dtype=float); valid=np.isfinite(np.diag(a))
    ids=np.flatnonzero(valid); result=pd.Series('Unavailable',index=names,dtype=object)
    if not len(ids):return result
    if len(ids)==1:result.iloc[ids]='No qualifying group';return result
    b=a[np.ix_(ids,ids)]; d=np.where(np.isfinite(b),1-np.clip(b,-1,1),3.0); np.fill_diagonal(d,0)
    c=fcluster(linkage(squareform(d),method='complete'),t=1-threshold+1e-12,criterion='distance')
    sets=sorted([ids[c==k] for k in np.unique(c)],key=lambda x:(-len(x),x[0]))
    for k,s in enumerate(sets):result.iloc[s]=f'Group {k+1}' if len(s)>1 else 'No qualifying group'
    return result
