"""Exercise all markets and categories against an isolated synthetic snapshot."""
import hashlib,json
from pathlib import Path
import pandas as pd
import pytest

def test_navigation(tmp_path,monkeypatch):
    pytest.importorskip('pyarrow')
    pytest.importorskip('streamlit')
    from streamlit.testing.v1 import AppTest
    from rotation.dashboard_model import universe
    files={}; groups=[]
    def write(path,frame):
        p=tmp_path/path;p.parent.mkdir(parents=True,exist_ok=True);frame.to_parquet(p,index=False)
        b=p.read_bytes();files[path]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
    dates=pd.date_range('2025-01-01','2025-03-31',freq='B')
    for scope in ['Global','USA','India']:
        for cat in ['asset','sector','factor']+(['country'] if scope=='Global' else []):
            frame=pd.DataFrame({'date':dates,'ticker':next(iter(universe(scope,cat))),'label':'Test exposure','price':range(100,100+len(dates))})
            write(f'{scope}/{cat}/daily-2025.parquet',frame);groups.append({'scope':scope,'category':cat})
    write('overview.parquet',frame)
    (tmp_path/'manifest.json').write_text(json.dumps(dict(schema=1,generation='test',published_at='2025-03-31',groups=groups,files=files,independent_prices=True)))
    monkeypatch.setenv('DASHBOARD_LOCAL',str(tmp_path))
    app=AppTest.from_file(str(Path(__file__).with_name('app.py')),default_timeout=90).run()
    for market in ['Global','USA','India','Wiki','Global']:
        app.radio(key="market_navigation").set_value(market).run()
        assert not app.exception and not app.error, (market, [e.value for e in app.error], [e.value for e in app.exception])
        if market=='Wiki':continue
        for cat in (['country','asset','sector','factor'] if market=='Global' else ['asset','sector','factor']):
            app.radio(key=market+"rotation").set_value(cat).run()
            assert not app.exception and not app.error, (market, [e.value for e in app.error], [e.value for e in app.exception])
            prefix='widget:'+market+':'+cat+(':All exposures:None:' if cat=='asset' else ':')
            assert {prefix+'selection',prefix+'rrg_focus'} <= {w.key for w in app.multiselect}
        app.multiselect(key='widget:'+market+':'+cat+':selection').set_value([]).run()
        assert not app.exception and not app.error, (market, [e.value for e in app.error], [e.value for e in app.exception])
        app.radio(key=market+"rotation").set_value('holdings').run()
        assert not app.exception and not app.error, (market, [e.value for e in app.error], [e.value for e in app.exception])
        assert any('Holdings membership snapshot unavailable' in w.value for w in app.warning)

        app.radio(key=market+'rotation').set_value('correlation').run()
        assert not app.exception and not app.error, (market, [e.value for e in app.error], [e.value for e in app.exception])
        assert any(t.value == 'Correlation & Relationships' for t in app.title), (market, [t.value for t in app.title])

        if market != 'Global':
            app.radio(key=market+"rotation").set_value('flow').run()
            assert not app.exception and not app.error
            assert any('Money flow requires' in x.value for x in app.info)
