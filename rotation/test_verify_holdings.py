from .verify_holdings import missing_components


def test_missing_india_prices_is_explicit():
    files = {f'holdings/{s}-membership.parquet': {} for s in ('india', 'usa', 'global')}
    files['holdings/us-shared-prices-2026.parquet'] = {}
    assert missing_components(files) == ['holdings/india-prices-*.parquet']
    files['holdings/india-prices-2026.parquet'] = {}
    assert missing_components(files) == []
