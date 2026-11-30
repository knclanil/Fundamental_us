"""Conservative untagged earnings table reader: explicit quarter/date headers only."""
import re
from datetime import date
from decimal import Decimal, InvalidOperation


def parse_html_eps(soup, end):
    day = date.fromisoformat(end)
    dates = {day.strftime('%B %d, %Y').replace(' 0',' '), day.strftime('%b %d, %Y').replace(' 0',' '), end}
    found = {}
    for table in soup.find_all('table'):
        rows = [[re.sub(r'\s+', ' ', c.get_text(' ', strip=True)).strip() for c in r.find_all(['td','th'], recursive=False)] for r in table.find_all('tr')]
        # Only rectangular tables with a single explicit quarter/date column.
        columns = set()
        for row in rows:
            for i, cell in enumerate(row):
                if re.search(r'\b(three months ended|fourth quarter|quarter ended)\b', cell, re.I) and any(d.lower() in cell.lower() for d in dates):
                    columns.add(i)
        if len(columns)!=1: continue
        i=next(iter(columns))
        for row in rows:
            if not row or i==0 or i>=len(row): continue
            label=row[0].lower().strip(' :')
            if not re.search(r'earnings per (?:common )?share|net (?:income|loss) per (?:common )?share',label): continue
            if 'adjusted' in label or 'continuing' in label or 'non-gaap' in label: continue
            metric='eps_diluted' if 'diluted' in label else 'eps_basic' if 'basic' in label else None
            if not metric: continue
            raw=row[i].replace('$','').replace(',','').strip()
            if raw.startswith('(') and raw.endswith(')'): raw='-'+raw[1:-1]
            if not re.fullmatch(r'-?\d+\.\d{1,4}',raw): continue
            try: found.setdefault(metric,set()).add(Decimal(raw))
            except InvalidOperation: continue
    return {m:next(iter(v)) for m,v in found.items() if len(v)==1}
