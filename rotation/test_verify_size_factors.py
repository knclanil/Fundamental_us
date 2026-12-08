import pandas as pd
from .verify_size_factors import EXPECTED, validate

def test_complete_and_incomplete():
    rows = [(code, f'{code}-{i}', f'{code}-{i}', 'FACTOR') for code,n in EXPECTED.items() for i in range(n)]
    frame = pd.DataFrame(rows, columns=['index_code','isin','symbol','category'])
    assert validate(frame)['valid']
    assert not validate(frame.iloc[:-1])['valid']
    frame.loc[499,'isin'] = frame.loc[0,'isin']
    assert validate(frame)['conflicts'] == 1
    assert not validate(frame)['valid']
