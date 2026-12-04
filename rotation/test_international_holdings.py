import pandas as pd
from rotation.international_holdings import memberships

def test_verified_membership_and_foreign_identity():
    row=dict(location='Japan',exchange='Tokyo',ticker='ABC',name='Example',asset_class='Equity',sector='Technology',category='global_factor',portfolio_id='1',fund_name='Unknown fund')
    m=memberships(pd.DataFrame([row]),'Global')
    assert set(m.category)=={'COUNTRY','SECTOR','FACTOR'}
    assert m['isin'].nunique()==1 and m.symbol.str.startswith('unmapped:').all()
    assert 'portfolio:1' in set(m.index_code)
    assert memberships(pd.DataFrame([row]),'USA').empty
