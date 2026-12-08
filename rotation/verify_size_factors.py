"""Report size membership coverage without blocking unrelated publication."""
import json
from pathlib import Path
import pandas as pd

EXPECTED = {'NIFTY_100': 100, 'NIFTY_MIDCAP_150': 150, 'NIFTY_SMALLCAP_250': 250}

def validate(frame):
    z = frame[frame.index_code.isin(EXPECTED)].copy()
    z = z[z.category.str.upper().eq('FACTOR')].dropna(subset=['isin','symbol'])
    counts = z.groupby('index_code')['isin'].nunique().reindex(EXPECTED, fill_value=0).to_dict()
    conflicts = int(z.groupby('isin').index_code.nunique().gt(1).sum())
    report = {'counts': counts, 'unique': int(z['isin'].nunique()), 'conflicts': conflicts}
    report['valid'] = counts == EXPECTED and report['unique'] == 500 and conflicts == 0
    return report

def main(root):
    report = validate(pd.read_parquet(Path(root)/'holdings/india-membership.parquet'))
    path = Path('pilot-evidence/size_publication_validation.json')
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(report, indent=2))
    print(json.dumps(report))
    if not report['valid']:
        print('::warning::Incomplete size factors; publishing available data only. See size_publication_validation.json')
    return report

if __name__ == '__main__':
    import sys
    main(sys.argv[1])
