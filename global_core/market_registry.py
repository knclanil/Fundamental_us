"""Source-derived Global exposure registry; fund IDs are not inferred from order."""
import json
from pathlib import Path
from urllib.parse import urlparse, parse_qs
ROOT=Path(__file__).parent
INVENTORY=json.loads((ROOT/'market_inventory.json').read_text())
GLOBAL_PORTFOLIOS={p:'global_factor' for p in '271538 275382 239499 239605 271540'.split()}
GLOBAL_PORTFOLIOS.update({p:'global_sector' for p in '239740 239744 239753 239739 239742 239741 239751 239745 239748 239750'.split()})
DISABLED_SYMBOLS={"ISZE"}
PRICE_ALIASES={}

def provider_symbol(ticker):
    return PRICE_ALIASES.get(ticker,ticker)

# Prioritize the asset universe before other categories when acquisition is time-limited.
GLOBAL_SYMBOLS=list(dict.fromkeys(['VT','ACWI','SLV','BNDW','URTH','VWO','EMB','EMLC'] + list(INVENTORY['asset']) + sorted({t for group in INVENTORY.values() for t in group})))
GLOBAL_SYMBOLS=[t for t in GLOBAL_SYMBOLS if t not in DISABLED_SYMBOLS]

def exposures():
    return [dict(ticker=t,category=c,label=label,benchmark='ACWI') for c,group in INVENTORY.items() for t,label in group.items() if t not in DISABLED_SYMBOLS]+[dict(ticker='ACWI',category='benchmark',label='Global equities benchmark',benchmark='ACWI')]
