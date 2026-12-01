from .analytics_v70 import definitions
from .expansion import ExpansionStore
from .market_v60 import SCHEMA
from .run import TABLES
from types import SimpleNamespace

def test_view_dependencies_and_shadow_names():
    store=ExpansionStore.__new__(ExpansionStore);store.dataset='p.d'
    TABLES.update(SCHEMA)
    try:
        views=dict(definitions(store))
        assert set(views) == {
            'market_rotation_daily', 'market_rotation_current',
            'market_rotation_weekly', 'market_holdings_current',
            'market_holdings_changes', 'market_holdings_overlap',
            'market_holdings_matched', 'market_weighted_fundamentals',
            'market_breadth',
        }
        assert '`p.d.v52_ft_financials`' in views['market_weighted_fundamentals']
        assert '`p.d.ft_asset_daily_price`' in views['market_rotation_daily']
        assert 'covered_weight_pct' in views['market_weighted_fundamentals']
        assert 'retrieved_at DESC' in views['market_holdings_current']
    finally:
        for n in SCHEMA:TABLES.pop(n,None)

def test_phase_budget():
    from .expansion import QueryBudgetReached
    import pytest
    s=ExpansionStore.__new__(ExpansionStore);s.bytes=1020*1024**2;s.run_budget=1024**3
    with pytest.raises(QueryBudgetReached):s.q('SELECT 1')


def test_identity_aggregate_uses_input_column():
    store=ExpansionStore.__new__(ExpansionStore);store.dataset='p.d'
    sql=dict(definitions(store))['market_holdings_matched']
    assert 'ANY_VALUE(i.company_id) company_id' in sql
    assert 'HAVING COUNT(DISTINCT i.company_id)=1' in sql
    assert 'HAVING COUNT(DISTINCT company_id)' not in sql
