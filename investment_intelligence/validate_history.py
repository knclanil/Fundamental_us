"""Fail before publication if historical outputs are missing or malformed."""
from pathlib import Path
import pandas as pd

def validate(root):
    ids=pd.read_csv(root/'history-identities.csv',dtype={'company_id':str})
    assert {'market','company_id','ticker','name'} <= set(ids.columns)
    for market in ('USA','India'):
        path=root/f'history-{market}.parquet'
        frame=pd.read_parquet(path)
        assert {'market','company_id','frequency','period_end'} <= set(frame.columns), path
        assert not frame.empty and set(frame.market)=={market}, path
        assert not frame.duplicated(['market','company_id','frequency','period_end']).any(), path
        assert not ids[ids.market.eq(market)].empty, market
        assert path.stat().st_size < 95*1024**2, f'{path} exceeds safe GitHub file size'
        print(f'{market}: {len(frame)} historical rows; {path.stat().st_size} bytes')

if __name__=='__main__':
    validate(Path('investment-output'))
