from datetime import datetime, timedelta, timezone
import pytest
from v4_mongodb.collector import flatten_facts, is_due, parse_universe


def test_multiple_units_preserve_observations():
    raw = {'facts': {'us-gaap': {'Example': {'units': {'USD': [{'val': 1}], 'shares': [{'val': 2}]}}}}}
    docs = list(flatten_facts(raw, 1))
    assert len({d['_id'] for d in docs}) == 2
    assert [d['observations'][0]['val'] for d in docs] == [1, 2]


def test_naive_mongo_timestamp():
    assert not is_due({'last_success_at': datetime.now(timezone.utc).replace(tzinfo=None)}, 7)
    assert is_due({'last_success_at': datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=8)}, 7)


def test_invalid_universe_row():
    with pytest.raises(ValueError):
        parse_universe({'fields': ['cik', 'ticker'], 'data': [[1]]})
