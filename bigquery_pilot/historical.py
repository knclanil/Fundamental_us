from fundamentals.filing_forms import ANNUAL, INTERIM, PERIODIC
"""Historical SEC submission discovery, retaining filing identity and dates."""
from datetime import date, timedelta


def discover(client, cik, end, today, cache, errors):
    root='https://data.sec.gov/submissions/'
    key=f'CIK{cik:010d}.json'
    if key not in cache: cache[key]=client.get_json(root+key)
    filings=cache[key]['filings']; stop=min(str(today),str(date.fromisoformat(end)+timedelta(days=100)))
    batches=[filings['recent']]
    for item in filings.get('files',[]):
        if item.get('filingTo','')<end or item.get('filingFrom','9999')>stop: continue
        name=item['name']
        try:
            if name not in cache: cache[name]=client.get_json(root+name)
            batches.append(cache[name])
        except Exception as exc: errors.append(dict(period_end=end,document=name,error=type(exc).__name__))
    seen=set()
    for batch in batches:
        for i,form in enumerate(batch['form']):
            filed=batch['filingDate'][i]; acc=batch['accessionNumber'][i]
            if acc in seen or not end<=filed<=stop: continue
            if form not in PERIODIC+('8-K','8-K/A'): continue
            items=batch.get('items',['']*len(batch['form']))[i] or ''
            if form.startswith('8-K') and items and '2.02' not in items: continue
            seen.add(acc)
            yield form,filed,acc,batch['primaryDocument'][i]
