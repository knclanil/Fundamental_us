"""Require all holdings components before replacing the published generation."""
import json
import sys
from pathlib import Path


def missing_components(files):
    missing = [f'holdings/{scope}-membership.parquet' for scope in ('india', 'usa', 'global')
               if f'holdings/{scope}-membership.parquet' not in files]
    for prefix in ('holdings/india-prices-', 'holdings/us-shared-prices-'):
        if not any(k.startswith(prefix) and k.endswith('.parquet') for k in files):
            missing.append(prefix + '*.parquet')
    return missing


def verify(path):
    files = json.loads((Path(path) / 'manifest.json').read_text())['files']
    missing = missing_components(files)
    if missing:
        raise RuntimeError('Holdings extraction incomplete: ' + ', '.join(missing)
                           + '; inspect holdings extraction reports; retaining previous generation')


if __name__ == '__main__':
    verify(sys.argv[1])
