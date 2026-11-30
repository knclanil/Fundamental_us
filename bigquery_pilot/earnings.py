"""Conservative inline-XBRL EPS fallback from official SEC earnings exhibits.
Explicit quarter/date HTML tables are a conservative fallback.
"""
from datetime import date,timedelta
import time
from decimal import Decimal,InvalidOperation
from bs4 import BeautifulSoup
from .html_eps import parse_html_eps
from .disclosure import parse_disclosure
from .historical import discover

class EarningsRecovery:
    def __init__(self,client,cik,today):
        self.client=client; self.cik=cik; self.today=today; self.errors=[]; self.cache={}; self.filings={}; self.documents={}; self.attempts=[]
    def html(self,url):
        if url not in self.documents:
            time.sleep(self.client.min_interval)
            r=self.client.session.get(url,timeout=35,headers={'Accept':'text/html'}); r.raise_for_status(); self.documents[url]=r.content
        return BeautifulSoup(self.documents[url],'html.parser')
    def get(self,end,metric):
        if end not in self.cache:
            self.cache[end]={}
            try: self.cache[end]=self.scan(end)
            except Exception as exc: self.errors.append({'period_end':end,'error':type(exc).__name__})
        return self.cache[end].get(metric)
    def scan(self,end):
        found={}
        for form,filed,acc,primary in discover(self.client,self.cik,end,self.today,self.filings,self.errors):
            base=f'https://www.sec.gov/Archives/edgar/data/{self.cik}/{acc.replace("-", "")}/'
            docs=[primary] if form.startswith(('10-K','10-Q')) else []
            if form.startswith('8-K'):
                try: index=self.html(base+acc+'-index.htm')
                except Exception as exc:
                    self.errors.append(dict(period_end=end,accession=acc,error=type(exc).__name__)); continue
                for row in index.find_all('tr'):
                    cells=row.find_all('td')
                    if len(cells)>=4 and cells[3].get_text(strip=True).upper().startswith('EX-99'):
                        link=cells[2].find('a'); name=link.get('href','').split('/')[-1] if link else ''
                        if name.endswith(('.htm','.html')): docs.append(name)
            for doc in dict.fromkeys(docs):
                try:
                    soup=self.html(base+doc)
                    tagged=parse_eps(soup,end)
                    disclosure=parse_disclosure(soup,end)
                    diagnostics=[]
                    untagged=parse_html_eps(soup,end,diagnostics)
                except Exception as exc:
                    self.errors.append(dict(period_end=end,url=base+doc,error=type(exc).__name__)); continue
                self.attempts.append(dict(period_end=end,url=base+doc,form=form,table_diagnostics=diagnostics,metrics=sorted(set(tagged)|set(disclosure)|set(untagged))))
                for metric,value in {**untagged,**disclosure,**tagged}.items():
                    found.setdefault(metric,[]).append(dict(value=value,source="SEC_INLINE_XBRL" if metric in tagged else "SEC_EPS_TEXT_BLOCK" if metric in disclosure else "SEC_EARNINGS_HTML",acquisition_method="REPORTED" if metric in tagged else "RECOVERED_HTML",accession_number=acc,filing_date=filed,url=base+doc,period_end=end))
        return {m:max(rows,key=lambda r:r['filing_date']) for m,rows in found.items() if len({r['value'] for r in rows})==1}

def parse_eps(soup,end):
    contexts={}; units={}
    for node in soup.find_all(lambda t:t.name.split(':')[-1]=='unit'):
        measures=[x.get_text(strip=True).split(':')[-1] for x in node.find_all(lambda t:t.name.split(':')[-1]=='measure')]
        if measures==['USD','shares']: units[node.get('id')]='USD/shares'
        elif measures==['shares']: units[node.get('id')]='shares'
    for node in soup.find_all(lambda t:t.name.split(':')[-1]=='context'):
        if node.find(lambda t:t.name.split(':')[-1] in ('segment','scenario')): continue
        start=node.find(lambda t:t.name.split(':')[-1]=='startdate'); finish=node.find(lambda t:t.name.split(':')[-1]=='enddate')
        if start and finish and finish.get_text(strip=True)==end and 75<=(date.fromisoformat(end)-date.fromisoformat(start.get_text(strip=True))).days+1<=105: contexts[node.get('id')]=True
    out={}
    for node in soup.find_all(lambda t:t.name.split(':')[-1]=='nonfraction'):
        metric={'us-gaap:earningspersharebasic':'eps_basic','us-gaap:earningspersharediluted':'eps_diluted','us-gaap:weightedaveragenumberofsharesoutstandingbasic':'weighted_average_basic','us-gaap:weightedaveragenumberofdilutedsharesoutstanding':'weighted_average_diluted'}.get(node.get('name','').lower())
        if not metric or node.get('contextref') not in contexts or units.get(node.get('unitref')) != ('shares' if metric.startswith('weighted_') else 'USD/shares'): continue
        try:
            value=Decimal(node.get_text(strip=True).replace(',',''))*10**int(node.get('scale','0'))
            if node.get('sign')=='-':value=-value
            if value.is_finite():out.setdefault(metric,set()).add(value)
        except (InvalidOperation,ValueError):continue
    return {m:next(iter(v)) for m,v in out.items() if len(v)==1}
