"""Regression coverage for the dashboard's RRG renderer keyword arguments."""
import pandas as pd
import plotly.graph_objects as go
from frontend.rrg_visual import add_trail


def test_renderer_keywords_and_focus():
    z = pd.DataFrame({'rs': [99., 101.], 'rm': [98., 102.]},
                     index=pd.date_range('2025-01-01', periods=2))
    fig = go.Figure()
    add_trail(fig, z, 'Gold', 0, True, True, color='#FBBF24', arrows=True)
    add_trail(fig, z, 'Silver', 1, False, True, color='#AAAAAA', arrows=False)
    assert len(fig.layout.annotations) == 1
    assert fig.data[0].line.color == '#FBBF24'
    assert fig.data[2].opacity == .16
    assert fig.data[2].line.color == '#AAAAAA'
    fig.to_json()


def test_legacy_positional_call():
    z = pd.DataFrame({'rs': [100.], 'rm': [100.]},
                     index=pd.date_range('2025-01-01', periods=1))
    fig = go.Figure()
    add_trail(fig, z, 'Gold', 0, False, False)
    assert len(fig.data) == 1
    assert not fig.layout.annotations


def test_smooth_trail_preserves_observations():
    z = pd.DataFrame({'rs': [99., 103., 102., 101.], 'rm': [98., 101., 104., 102.]},
                     index=pd.date_range('2025-01-01', periods=4))
    fig = go.Figure()
    add_trail(fig, z, 'Gold', 0, False, False)
    trace = fig.data[0]
    assert trace.line.shape == 'spline'
    assert trace.line.smoothing == 0.65
    assert list(trace.x) == z.rs.tolist()
    assert list(trace.y) == z.rm.tolist()
    arrow = fig.layout.annotations[0]
    assert (arrow.x, arrow.y) == (101., 102.)
    assert (arrow.ax, arrow.ay) == (101.25, 102.5)
    fig.to_json()
