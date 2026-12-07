import importlib.util
import sys
import types
from pathlib import Path
import pandas as pd
from rotation.exposure import exposure, exposure_with_totals


def test_frontend_with_old_engine(monkeypatch):
    old = types.ModuleType('rotation.exposure')
    old.exposure = exposure
    monkeypatch.setitem(sys.modules, 'rotation.exposure', old)
    monkeypatch.setitem(sys.modules, 'streamlit', types.ModuleType('streamlit'))
    flow = types.ModuleType('rotation.flow_dashboard')
    flow.mapping = lambda mem, scope: mem
    monkeypatch.setitem(sys.modules, 'rotation.flow_dashboard', flow)
    spec = importlib.util.spec_from_file_location('exposure_compat', Path(__file__).resolve().parents[1] / 'frontend/exposure.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    links = pd.DataFrame([('A','Sector','Banks'),('B','Sector','Banks'),('A','Factor','Value'),('A','Factor','Quality'),('C','Factor','Value')], columns=['ticker','level','group'])
    for direction in ('sector','factor'):
        actual = module._local_exposure_with_totals(links, direction)
        expected = exposure_with_totals(links, direction)
        for a, e in zip(actual, expected):
            pd.testing.assert_frame_equal(a,e)
