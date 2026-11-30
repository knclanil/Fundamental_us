"""Conservative EPS disclosure reader; column dates override outer text-block context."""
import re
from datetime import date
from decimal import Decimal
from bs4 import BeautifulSoup


def grid(table):
    cells = {}
    for i, row in enumerate(table.find_all('tr')):
        if row.find_parent('table') is not table:
            continue
        j = 0
        for cell in row.find_all(['td','th'], recursive=False):
            while (i,j) in cells: j += 1
            text = ' '.join(cell.stripped_strings)
            for a in range(min(int(cell.get('rowspan',1)),100)):
                for b in range(min(int(cell.get('colspan',1)),100)):
                    cells[i+a,j+b] = text
            j += min(int(cell.get('colspan',1)),100)
    if not cells: return []
    return [[cells.get((i,j),'') for j in range(max(c[1] for c in cells)+1)] for i in range(max(c[0] for c in cells)+1)]


def parse_disclosure(soup, end):
    day = date.fromisoformat(end)
    monthday = day.strftime('%B %d').replace(' 0',' ')
    found = {}
    blocks = soup.find_all(lambda t: t.name.split(':')[-1]=='nonnumeric' and t.get('name','').lower()=='us-gaap:earningspersharetextblock')
    for block in blocks:
        if block.get('continuedat'): continue  # incomplete disclosure is not safe
        if not block.find('table'):
            block = BeautifulSoup(block.get_text(), 'html.parser')
        text = ' '.join(block.stripped_strings).lower()
        equal = bool(re.search(r'earnings.{0,100}per common share.{0,120}assuming dilution.{0,60}(?:are the same|are equal) in each period',text))
        for table in block.find_all('table'):
            rows = grid(table)
            if not rows: continue
            # Header ends at first financial row; no inference from outer context.
            k = next((i for i,r in enumerate(rows) if re.search(r'net income|weighted.average|earnings.*per.*share|dividends',r[0],re.I) and not any(re.search(r'months ended|quarter ended',v,re.I) for v in r) and not all(re.fullmatch(r'20[0-9]{2}',v) for v in r[1:] if v.strip()) and any(re.fullmatch(r'[\d,.()$ -]+',v) and v.strip() for v in r[1:])),len(rows))
            cols=[]
            for j in range(1,len(rows[0])):
                h=' '.join(r[j] for r in rows[:k]).lower()
                if re.search(r'three months ended|fourth quarter|quarter ended',h) and not re.search(r'nine months|twelve months|year ended|six months',h) and ((monthday.lower() in h and str(day.year) in h) or end in h): cols.append(j)
            if len(cols)!=1: continue
            j=cols[0]
            for row in rows[k:]:
                label=row[0].lower(); raw=row[j].strip().replace(',','').replace('$','').strip()
                if re.search(r'adjusted|continuing operations|non.gaap',label): continue
                if raw.startswith('(') and raw.endswith(')'): raw='-'+raw[1:-1]
                if not re.fullmatch(r'-?\d+(?:\.\d+)?',raw): continue
                value=Decimal(raw); metrics=[]
                if re.search(r'earnings.*per (?:common )?share|net (?:income|loss).*per (?:common )?share',label):
                    if 'diluted' in label or 'assuming dilution' in label: metrics=['eps_diluted']
                    elif 'basic' in label: metrics=['eps_basic']
                    elif equal: metrics=['eps_basic','eps_diluted']
                elif 'weighted-average' in label or 'weighted average' in label:
                    if 'shares' not in label: continue
                    if 'millions' in label: value*=1000000
                    elif 'thousands' in label: value*=1000
                    elif 'shares outstanding' not in label or 'in millions' in text or 'in thousands' in text: continue
                    if value<=0: continue
                    if 'diluted' in label: metrics=['weighted_average_diluted']
                    elif 'basic' in label or 'common shares outstanding' in label: metrics=['weighted_average_basic']
                for m in metrics: found.setdefault(m,set()).add(value)
    return {m:next(iter(v)) for m,v in found.items() if len(v)==1}
