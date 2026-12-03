"""Plotly RRG trails with directional arrows and focus styling."""
import plotly.graph_objects as go
from plotly.colors import qualitative
from rotation.hierarchy import quadrant, PALETTE

def add_trail(fig, z, name, index, focused, has_focus, color=None, arrows=True, rotation_colors=False):
    color=color or qualitative.Safe[index % len(qualitative.Safe)]
    active=focused or not has_focus
    opacity=1 if active else .16
    x=z.rs.tolist(); y=z.rm.tolist()
    if rotation_colors:
        color=PALETTE[quadrant(x[-1],y[-1])]
    fig.add_scatter(x=x,y=y,mode='lines+markers',name=name,legendgroup=name,opacity=opacity,line=dict(color=color,width=3 if focused else 1.6,shape="spline",smoothing=0.65),marker=dict(color=[PALETTE[quadrant(a,b)] for a,b in zip(x,y)] if rotation_colors else color,size=[4]*(len(x)-1)+[11 if active else 7]),customdata=[[str(dt.date()),quadrant(a,b)] for dt,a,b in zip(z.index,x,y)],hovertemplate='%{customdata[0]}<br>RS %{x:.2f}<br>RM %{y:.2f}<br>%{customdata[1]}<extra>%{fullData.name}</extra>')
    # Arrow from the last distinct observation to the current endpoint.
    for i in (range(len(x)-2,-1,-1) if arrows else []):
        if x[i]!=x[-1] or y[i]!=y[-1]:
            fig.add_annotation(x=x[-1],y=y[-1],ax=x[-1]+0.25*(x[i]-x[-1]),ay=y[-1]+0.25*(y[i]-y[-1]),xref='x',yref='y',axref='x',ayref='y',text='',showarrow=True,arrowhead=3,arrowsize=1.2,arrowwidth=2.5 if focused else 1.5,arrowcolor=color,opacity=opacity)
            break
    if focused:
        fig.add_scatter(x=[x[-1]],y=[y[-1]],mode='markers+text',text=[name],textposition='top center',marker=dict(size=15,color=color,line=dict(color='white',width=2)),showlegend=False,legendgroup=name,hoverinfo='skip')
