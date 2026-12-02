import pandas as pd
from knowledge_graph_render import network, TIERS, COLORS

def test_app_render_contract():
    nodes={'India':'Country','SBIN':'Holding','Value':'Factor'}
    edges={('India','SBIN'),('SBIN','Value')}
    rot=pd.DataFrame({'Rotation':['Leading','Improving']},index=['India','Value'])
    fig=network(nodes,edges,rot,selected='India',depth=2,offset=0,limit=40,layers=TIERS,quadrants=list(COLORS),labels={'SBIN':'SBIN — State Bank of India'})
    assert any('SBIN — State Bank of India' in (trace.text if trace.text is not None else []) for trace in fig.data)
    assert fig.to_json()
