"""Fixed, deliberately diverse pilot; verify identities against SEC before use."""
UNIVERSE = {'AAPL': (320193,'technology'), 'JPM': (19617,'banking'),
            'XOM': (2115436,'energy'), 'WMT': (104169,'retail'),
            'AMT': (1053507,'reit')}

def combine(batches, tables):
    result = {}
    for name,(keys,*_) in tables.items():
        unique = {}
        for batch in batches:
            for row in batch[name]:
                k = tuple(row[x] for x in keys.split(','))
                if k in unique and unique[k] != row:
                    raise ValueError(f'Conflicting staging key in {name}: {k}')
                unique[k] = row
        result[name] = list(unique.values())
    return result
