import importlib.util
import sys
import types
from pathlib import Path
import pandas as pd
from rotation.exposure import exposure


def test_frontend_with_old_engine(monkeypatch):
    old = types.ModuleType('rotation.exposure')
    old.exposure = exposure
    monkeypatch.setitem(sys.modules, 'rotation.exposure', old)
    monkeypatch.setitem(sys.modules, 'streamlit', types.ModuleType('streamlit'))
    plotly = types.ModuleType('plotly')
    plotly.__path__ = []
    plotly.graph_objects = types.ModuleType('plotly.graph_objects')
    monkeypatch.setitem(sys.modules, 'plotly', plotly)
    monkeypatch.setitem(sys.modules, 'plotly.graph_objects', plotly.graph_objects)
    flow = types.ModuleType('rotation.flow_dashboard')
    flow.mapping = lambda mem, scope: mem
    monkeypatch.setitem(sys.modules, 'rotation.flow_dashboard', flow)
    spec = importlib.util.spec_from_file_location('exposure_compat', Path(__file__).resolve().parents[1] / 'frontend/exposure.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    links = pd.DataFrame([('A','Sector','Banks'),('B','Sector','Banks'),('A','Factor','Value'),('A','Factor','Quality'),('C','Factor','Value')], columns=['ticker','level','group'])
    total = 'Total (unique)'
    for direction, n in [('sector', 1), ('factor', 2)]:
        pct, counts = module._local_exposure_with_totals(links, direction)
        assert counts.loc[total, total] == n
        assert pct.loc[total, total] == 100
        assert counts.index[-1] == counts.columns[-1] == total
        assert counts.loc[total].iloc[:-1].is_monotonic_decreasing
        assert counts[total].iloc[:-1].is_monotonic_decreasing
        if direction == 'sector':
            assert counts.loc['Banks', 'Value'] == 1
            assert pct.loc['Banks', 'Value'] == 50
        else:
            assert counts.loc['Value', 'Sector unavailable'] == 1
            assert pct.loc['Quality', total] == 50
