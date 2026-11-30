"""Extract explicit quarter columns from earnings tables, including split headers."""
import re
from datetime import date
from decimal import Decimal
from .disclosure import grid


def parse_html_eps(soup,end,diagnostics=None):
    day=date.fromisoformat(end); found={}
    for table in soup.find_all('table'):
        rows=grid(table)
        if not rows: continue
        caption=table.find('caption')
        if caption and re.search(r'non.gaap|adjusted',caption.get_text(' ',strip=True),re.I): continue
        header=[]; section=''; cols=[]
        for row in rows:
            label=next((v for v in row if v.strip()), '').lower().strip(' :')
            if re.search(r'non.gaap|adjusted|continuing operations',label):
                section=''; continue
            if re.search(r'(?:earnings|net income|net loss|net income \(loss\)) per (?:common )?share|per share earnings',label):
                section='eps'
            elif re.search(r'weighted.average.*shares|shares used in computing',label): section='shares'
            elif not re.fullmatch(r'(?:basic|diluted|basic and diluted)(?:\s*\([0-9]+\))?',label): section=''
            metric=None
            if section and re.search(r'\bbasic\b|\bdiluted\b',label):
                metric=('eps_' if section=='eps' else 'weighted_average_')
            if not metric:
                if not cols and len(header)<12: header.append(row)
                continue
            if not cols:
                for j in range(1,len(row)):
                    h=' '.join(r[j] for r in header).lower()
                    h=re.sub(r'\s*,\s*',', ',h)
                    h=re.sub(r'\s+',' ',h)
                    md=[day.strftime('%B %d').replace(' 0',' ').lower(),day.strftime('%b %d').replace(' 0',' ').lower()]
                    h=re.sub(r'\s+0(\d)\b',r' \1',h)
                    if re.search(r'three months ended|3 months ended|fourth quarter|quarter ended',h) and not re.search(r'year ended|nine months|six months|twelve months',h) and (end in h or (any(x in h for x in md) and str(day.year) in h)): cols.append(j)
            if not cols:
                if diagnostics is not None: diagnostics.append({'label':label,'reason':'NO_EXACT_QUARTER_COLUMN'})
                continue
            vals=set()
            for j in cols:
                raw=row[j].replace('$','').replace(',','').strip()
                if raw.startswith('(') and raw.endswith(')'): raw='-'+raw[1:-1]
                if re.fullmatch(r'-?\d+(?:\.\d+)?',raw): vals.add(Decimal(raw))
            if len(vals)!=1:
                if diagnostics is not None: diagnostics.append({'label':label,'reason':'MISSING_OR_CONFLICTING_NUMERIC_CELL'})
                continue
            value=vals.pop()
            if section=='shares':
                text=' '.join(' '.join(r) for r in header).lower()+' '+label
                scales=set(re.findall(r'\b(?:millions|thousands)\b',text))
                if len(scales)!=1 or value<=0: continue
                value*=1000000 if 'millions' in scales else 1000
            for kind in ('basic','diluted'):
                if kind in label: found.setdefault(metric+kind,set()).add(value)
    return {m:next(iter(v)) for m,v in found.items() if len(v)==1}
