"""Minimum spanning forest over eligible pairwise return correlations."""
import numpy as np
import pandas as pd


def forest(m, sectors, scope='All relationships'):
    names=list(m.index); n=len(names)
    i,j=np.triu_indices(n,1); v=m.to_numpy()[i,j]
    s=np.array([sectors.get(t,'Unclassified') for t in names]); known=~np.isin(s,['Unclassified','Sector not available','Conflicting sector classification'])
    ok=np.isfinite(v)
    if scope!='All relationships':
        ok &= known[i]&known[j]&((s[i]!=s[j]) if scope=='Across sectors' else (s[i]==s[j]))
    i,j,v=i[ok],j[ok],v[ok]
    order=np.argsort(-v,kind='stable'); parent=list(range(n)); size=[1]*n
    def root(a):
        while parent[a]!=a:
            parent[a]=parent[parent[a]]; a=parent[a]
        return a
    edges=[]
    for k in order:
        a,b=int(i[k]),int(j[k]); x,y=root(a),root(b)
        if x==y:continue
        if size[x]<size[y]:x,y=y,x
        parent[y]=x;size[x]+=size[y];edges.append((names[a],names[b],float(v[k])))
        if len(edges)==n-1:break
    pairs=pd.DataFrame({'A':np.array(names,dtype=object)[i],'B':np.array(names,dtype=object)[j],'Correlation':v}).sort_values('Correlation',ascending=False)
    return edges,pairs


def positions(names,edges):
    """Deterministic layered forest layout; every node retained."""
    adj={t:[] for t in names}
    for a,b,_ in edges:adj[a].append(b);adj[b].append(a)
    seen=set(); pos={}; offset=0
    for root in sorted(names,key=lambda t:(-len(adj[t]),t)):
        if root in seen:continue
        levels=[[root]];seen.add(root)
        while True:
            nxt=[]
            for a in levels[-1]:
                for b in sorted(adj[a]):
                    if b not in seen:seen.add(b);nxt.append(b)
            if not nxt:break
            levels.append(nxt)
        width=max(map(len,levels))
        for depth,level in enumerate(levels):
            for k,t in enumerate(level):pos[t]=(offset+(width-len(level))/2+k,-depth)
        offset+=width+1
    return pos
