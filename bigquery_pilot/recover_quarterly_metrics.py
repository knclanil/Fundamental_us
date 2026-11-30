from fundamentals.filing_forms import ANNUAL, INTERIM, PERIODIC
"""Read-only SEC Company Facts recovery experiment; never writes databases."""
import os
from datetime import date, timedelta
from pathlib import Path
import pandas as pd
from fundamentals.sec_client import SecClient

TARGETS = [('AAPL', year, 'Q4') for year in range(2022, 2027)]
METRICS = {'eps_basic': ('EarningsPerShareBasic', 'USD/shares'),
           'eps_diluted': ('EarningsPerShareDiluted', 'USD/shares'),
           'liabilities_noncurrent': ('LiabilitiesNoncurrent', 'USD'),
           'liabilities_and_stockholders_equity': ('LiabilitiesAndStockholdersEquity', 'USD')}

def facts(payload, tag, unit='USD'):
    return payload.get('facts', {}).get('us-gaap', {}).get(tag, {}).get('units', {}).get(unit, [])

def days(row):
    return (date.fromisoformat(row['end']) - date.fromisoformat(row['start'])).days + 1

def period_end(payload, year, quarter):
    """Use filing fiscal labels only to locate the actual reporting dates."""
    annual = quarter == 'Q4'
    forms = tuple(f for f in PERIODIC if f.removesuffix('/A') in (ANNUAL if annual else INTERIM))
    bounds = (350, 380) if annual else (75, 105)
    candidates = [r['end'] for tag in ('NetIncomeLoss', 'OperatingIncomeLoss', 'RevenueFromContractWithCustomerExcludingAssessedTax')
                  for r in facts(payload, tag) if r.get('fy') == year and r.get('fp') == ('FY' if annual else quarter)
                  and r.get('form') in forms and r.get('start') and bounds[0] <= days(r) <= bounds[1]]
    return max(candidates, default=None)

def select(payload, tag, unit, end, start=None, accession=None):
    """Match exact dates; reject YTD EPS and conflicting latest observations."""
    if not end or (unit != 'USD' and not start):
        return None
    rows = [r for r in facts(payload, tag, unit) if r.get('end') == end
            and r.get('form') in PERIODIC+('8-K','8-K/A')
            and (not r.get('start') if unit == 'USD' else r.get('start') == start and 75 <= days(r) <= 105)
            and (accession is None or r.get('accn') == accession)]
    if not rows:
        return None
    latest = max(r.get('filed','') for r in rows)
    rows = [r for r in rows if r.get('filed','') == latest]
    if len({r['val'] for r in rows}) != 1:
        return None
    return max(rows, key=lambda r: r.get('accn',''))

def recover(payload, year, quarter):
    if quarter not in ('Q1','Q2','Q3','Q4'):
        raise ValueError('Invalid fiscal quarter')
    end = period_end(payload, year, quarter)
    previous = period_end(payload, year-1, 'Q4') if quarter == 'Q1' else period_end(payload, year, f'Q{int(quarter[1])-1}')
    start = (date.fromisoformat(previous)+timedelta(days=1)).isoformat() if previous else None
    for metric, (tag, unit) in METRICS.items():
        direct = select(payload, tag, unit, end, start)
        sources = [direct] if direct else []
        value = direct['val'] if direct else None
        method = 'REPORTED' if direct else 'MISSING_RETRY'
        if direct is None and metric == 'liabilities_noncurrent':
            current = select(payload, 'LiabilitiesCurrent', 'USD', end)
            if current and current.get('accn'):
                acc = current['accn']
                total = select(payload, 'Liabilities', 'USD', end, accession=acc)
                assets = select(payload, 'Assets', 'USD', end, accession=acc)
                equity = select(payload, 'StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest', 'USD', end, accession=acc)
                if total and total['val'] >= current['val']:
                    value = total['val'] - current['val']; sources = [total,current]; method = 'DERIVED_LIABILITIES_MINUS_CURRENT'
                elif assets and equity and assets['val']-equity['val'] >= current['val'] and not facts(payload, 'TemporaryEquityCarryingAmountAttributableToParent') and not facts(payload, 'RedeemableNoncontrollingInterestEquityCarryingAmount'):
                    value = assets['val']-equity['val']-current['val']; sources = [assets,equity,current]; method = 'DERIVED_ASSETS_MINUS_CONSOLIDATED_EQUITY_MINUS_CURRENT'
        yield dict(fiscal_year=year,fiscal_quarter=quarter,period_start=start,period_end=end,metric=metric,xbrl_tag=tag,unit=unit,value=value,acquisition_method=method,accession_number=';'.join(sorted({r.get('accn','') for r in sources})),filing_date=max((r.get('filed','') for r in sources),default=''),status='RECOVERED' if value is not None else 'MISSING',source='SEC_COMPANY_FACTS')

def main(targets=TARGETS, output='recovered_metrics.csv'):
    client = SecClient(os.environ['SEC_USER_AGENT'])
    mapping = {r['ticker'].upper(): str(r['cik_str']).zfill(10) for r in client.tickers()}
    cache = {}; rows = []
    for ticker, year, quarter in targets:
        cik = mapping.get(ticker.upper())
        try:
            if not cik: raise ValueError('Ticker not found')
            if cik not in cache: cache[cik] = client.company_facts(cik)
            rows.extend(dict(ticker=ticker,cik=cik,**r) for r in recover(cache[cik],year,quarter))
        except Exception as exc:
            rows.extend(dict(ticker=ticker,cik=cik,fiscal_year=year,fiscal_quarter=quarter,metric=m,xbrl_tag=t,unit=u,value=None,status='ACQUISITION_FAILED',error=type(exc).__name__) for m,(t,u) in METRICS.items())
    df = pd.DataFrame(rows)
    df['value'] = pd.Series([r['value'] for r in rows],dtype=object)
    Path(output).parent.mkdir(parents=True,exist_ok=True)
    df.to_csv(output,index=False)
    print(df.to_string(index=False)); print(df.status.value_counts())
    if (df.status == 'ACQUISITION_FAILED').any(): raise RuntimeError('Recovery acquisition failed; see CSV')
    return df

if __name__ == '__main__':
    main(output=os.getenv('RECOVERY_OUTPUT','recovered_metrics.csv'))
