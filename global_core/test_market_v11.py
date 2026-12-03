from .market_registry import INVENTORY, GLOBAL_SYMBOLS, GLOBAL_PORTFOLIOS, exposures
from .market_v11 import definitions
from bigquery_pilot.market_v60 import ASSETS, SECTORS, FACTORS, PORTFOLIOS


def test_inventory():
    expected={(t,c) for c,group in INVENTORY.items() for t in group if t!='ISZE'} | {('ACWI','benchmark')}
    assert {(r['ticker'],r['category']) for r in exposures()}==expected
    assert set(GLOBAL_SYMBOLS)=={t for t,c in expected}
    assert len(GLOBAL_SYMBOLS)==len(set(GLOBAL_SYMBOLS))
    assert {'SLV','BNDW','VT','ACWI','URTH','VWO','EMB','EMLC'} <= set(INVENTORY['asset'])
    assert len(set(GLOBAL_PORTFOLIOS)|set(PORTFOLIOS))==35


def test_views_preserve_scope():
    class Store: dataset='project.dataset'
    state={'tables':{'dm_ticker':{'target':'project.dataset.ind_g_0123456789abcdef_dm_ticker'}}}
    views=dict(definitions(Store(),state))
    assert 'ACWI' in views['global_rotation_daily']
    assert 'OUT_OF_SCOPE' in views['global_holdings_mapped']
    assert 'PROVISIONAL_TICKER_MATCH' in views['global_holdings_mapped']
    assert 'ind_current_dm_ticker' in views['global_holdings_mapped']
    assert 'v52_dm_instrument' in views['global_holdings_mapped']
    assert 'usa_mapped_weight_pct' in views['global_holdings_mapping_coverage']


def test_mapping_aggregates_reference_input_not_output_alias():
    class Store: dataset='project.dataset'
    sql=dict(definitions(Store(),{'tables':{}}))['global_holdings_mapped']
    assert sql.count('MIN(src.company_id) company_id') == 2
    assert sql.count('HAVING COUNT(DISTINCT src.company_id)=1') == 2
    assert 'COUNT(DISTINCT company_id)' not in sql


def test_price_recovery():
    from .market_registry import provider_symbol
    assert 'ISZE' not in GLOBAL_SYMBOLS
    assert provider_symbol('IVLU')=='IVLU' and 'IWVL' not in GLOBAL_SYMBOLS
    assert provider_symbol('SPY')=='SPY'
    assert '275382' in GLOBAL_PORTFOLIOS
