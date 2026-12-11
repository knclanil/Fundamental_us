import numpy as np
import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from plotly.colors import qualitative
from rotation.correlation import matrix
from rotation.correlation_groups import groups


def render_groups(z,n,method,labels,sectors,factors):
    threshold=st.slider('Minimum within-group correlation',.2,1.,.8,.05)
    color_by=st.radio('Color holdings by',['Sector','Factor'],horizontal=True)
    m=matrix(z,n,method); g=groups(m,threshold); names=list(m.index)
    categories={t:sectors.get(t,'Unclassified') for t in names}
    if color_by=='Factor':
        options=sorted({f for t in names for f in factors.get(t,[])})
        focus=st.multiselect('Factors to color (overlapping memberships shown as combinations)',options,default=options[:3],max_selections=4) if options else []
        categories={t:(' + '.join(f for f in focus if f in factors.get(t,[])) or ('Other factor memberships' if factors.get(t) else 'Unclassified')) for t in names}
    table=pd.DataFrame({'Holding':[labels[t] for t in names],'Group':g.values,'Sector':[sectors.get(t,'Unclassified') for t in names],'Factors':['; '.join(factors.get(t,[])) for t in names]},index=names)
    summary=[]; pos={}; order=list(dict.fromkeys(g.sort_values().values)); order=sorted(order,key=lambda k:(not k.startswith('Group '),int(k.split()[-1]) if k.startswith('Group ') else 0,k))
    cols=max(4,int(np.ceil(np.sqrt(len(order)*1.5))))
    for k,group in enumerate(order):
        ids=g.index[g.eq(group)].tolist(); b=m.loc[ids,ids].to_numpy(); v=b[np.triu_indices(len(ids),1)]; v=v[np.isfinite(v)]
        summary.append({'Group':group,'Holdings':len(ids),'Mean correlation':v.mean() if len(v) and group.startswith('Group ') else np.nan,'Minimum correlation':v.min() if len(v) and group.startswith('Group ') else np.nan})
        for i,t in enumerate(ids):
            a=i*2.399963; r=np.sqrt((i+.5)/len(ids));pos[t]=(k%cols*3+r*np.cos(a),-(k//cols)*3+r*np.sin(a))
    st.caption('Each dot is one holding. Group panels are categorical, not a distance map. Every pair inside a numbered group meets the threshold. Ungrouped holdings may still have qualifying pairs outside their assigned group.')
    fig=go.Figure(); palette=qualitative.Safe+qualitative.Dark24
    for i,c in enumerate(sorted(set(categories.values()))):
        ids=[t for t in names if categories[t]==c];fig.add_trace(go.Scattergl(x=[pos[t][0] for t in ids],y=[pos[t][1] for t in ids],mode='markers',name=c,marker=dict(size=8,color=palette[i%len(palette)]),text=[labels[t]+'<br>'+g[t]+'<br>'+table.loc[t,'Factors'] for t in ids],hovertemplate='%{text}<extra></extra>'))
    for k,group in enumerate(order):fig.add_annotation(x=k%cols*3,y=-(k//cols)*3+1.25,text=f'{group} ({int(g.eq(group).sum())})',showarrow=False)
    fig.update_layout(height=min(950,max(420,220*((len(order)+cols-1)//cols))),xaxis=dict(visible=False),yaxis=dict(visible=False),legend=dict(orientation='h'),margin=dict(t=35,b=10,l=10,r=10));st.plotly_chart(fig,use_container_width=True)
    st.dataframe(pd.DataFrame(summary),hide_index=True,use_container_width=True)
    selected=st.selectbox('Inspect group',order);st.dataframe(table[table.Group.eq(selected)],hide_index=True,height=300,use_container_width=True)
    i,j=np.triu_indices(len(names),1); v=m.to_numpy()[i,j]; direction=st.radio('Relationship scanner',['Move together','Move oppositely','Near zero'],horizontal=True); mask=np.isfinite(v)&({'Move together':v>=threshold,'Move oppositely':v<=-threshold,'Near zero':abs(v)<.2}[direction]);
    if st.checkbox('Across sectors only'):
        mask &= np.array([sectors.get(names[a],'Unclassified')!=sectors.get(names[b],'Unclassified') and all(sectors.get(names[x],'Unclassified') not in ['Unclassified','Sector not available','Conflicting sector classification'] for x in (a,b)) for a,b in zip(i,j)])
    pairs=pd.DataFrame({'Holding A':[labels[names[x]] for x in i[mask]],'Holding B':[labels[names[x]] for x in j[mask]],'Correlation':v[mask]}).sort_values('Correlation',ascending=direction!='Move together');st.caption(f'{len(pairs):,} qualifying pairs across all selected holdings');st.dataframe(pairs,height=350,hide_index=True,use_container_width=True);st.download_button('Download relationships',pairs.to_csv(index=False),'group-relationships.csv');st.download_button('Download all group memberships',table.to_csv(index=False),'correlation-groups.csv')
    with st.expander('What / How / Why'):st.write('Complete-link clustering uses 1 minus correlation and requires every within-group pair to meet the threshold. Missing pairs cannot qualify. Opposite and near-zero relationships are pairwise, not assumed transitive. Factor memberships overlap; color combinations preserve unique holdings. Historical relationships are descriptive, not forecasts.')
