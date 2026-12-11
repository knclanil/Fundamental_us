import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from rotation.correlation import matrix
from rotation.correlation_tree import forest,positions


def render_tree(z,n,method,labels,sectors):
    scope=st.radio('Relationship scope',['All relationships','Across sectors','Within sectors'],horizontal=True)
    threshold=st.slider('High correlation threshold',0.0,1.0,.8,.05)
    m=matrix(z,n,method); edges,pairs=forest(m,sectors,scope)
    strong=pairs[pairs.Correlation>=threshold]; names=list(m.index)
    a,b,c,d=st.columns(4);a.metric('Holdings',len(names));b.metric('Eligible pairs',len(pairs));c.metric('Tree connections',len(edges));d.metric('High correlation pairs',len(strong))
    st.caption(f'{len(names)-len(edges)} connected components including isolated holdings. The tree minimizes correlation distance over eligible pairs; weaker links may be necessary. All qualifying pairs appear in the table, not just tree edges.')
    pos=positions(names,edges); fig=go.Figure()
    for high,color in [(False,'#94a3b8'),(True,'#24978b')]:
        x=[];y=[]
        for a,b,r in edges:
            if (r>=threshold)!=high:continue
            x.extend([pos[a][0],pos[b][0],None]);y.extend([pos[a][1],pos[b][1],None])
        fig.add_trace(go.Scattergl(x=x,y=y,mode='lines',line=dict(color=color,width=1.5),name='High correlation' if high else 'Below threshold',hoverinfo='skip'))
    palette=['#527db5','#d3a34d','#8c75b5','#5b9e75','#c77b70','#64748b']
    for k,sector in enumerate(sorted({sectors.get(t,'Unclassified') for t in names})):
        ids=[t for t in names if sectors.get(t,'Unclassified')==sector]
        fig.add_trace(go.Scattergl(x=[pos[t][0] for t in ids],y=[pos[t][1] for t in ids],mode='markers',marker=dict(size=8,color=palette[k%len(palette)]),name=sector,text=[labels[t] for t in ids],hovertemplate='%{text}<extra></extra>'))
    fig.update_layout(height=600,margin=dict(l=5,r=5,t=10,b=5),xaxis=dict(visible=False),yaxis=dict(visible=False),dragmode='pan',legend=dict(orientation='h'))
    st.plotly_chart(fig,use_container_width=True)
    anchor=st.selectbox('Inspect holding',names,format_func=labels.get)
    def display(p):
        p=p.copy();p['Sector A']=p.A.map(sectors);p['Sector B']=p.B.map(sectors);p.A=p.A.map(labels);p.B=p.B.map(labels);return p
    st.markdown('#### Selected holding — eligible relationships')
    st.dataframe(display(pairs[(pairs.A==anchor)|(pairs.B==anchor)]),height=240,hide_index=True,column_config={'Correlation':st.column_config.NumberColumn(format='%+.2f')})
    st.markdown('#### All high-correlation pairs')
    st.dataframe(display(strong),height=420,hide_index=True,column_config={'Correlation':st.column_config.NumberColumn(format='%+.2f')})
    st.download_button('Download high-correlation pairs',display(strong).to_csv(index=False),'high-correlation-pairs.csv')
    st.download_button('Download tree connections',display(pd.DataFrame(edges,columns=['A','B','Correlation'])).to_csv(index=False),'minimum-spanning-tree.csv')
    with st.expander('What / How / Why'):
        st.write('What: a minimum spanning forest of holdings. How: Kruskal selects the strongest eligible correlations without cycles, equivalent to minimizing sqrt(2(1−correlation)). Why: reduce visual clutter while preserving all holdings. Missing pairs are never invented. Pairwise samples may differ; layout is topological, not a metric embedding. Current membership and historical correlations do not predict future returns.')
