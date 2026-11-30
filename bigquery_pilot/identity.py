from fundamentals.filing_forms import ANNUAL, INTERIM, PERIODIC
"""SEC preflight and explicitly approved historical registrant continuity."""
import json
from copy import deepcopy
from datetime import date,timedelta

TRANSITIONS={'XOM': {'predecessor':34088,'successor':2115436,'effective_date':'2026-07-01','continuity':'USER_APPROVED_MAPPING'}}

def submissions(client,cik):
    return client.get_json(f'https://data.sec.gov/submissions/CIK{cik:010d}.json')

def verify(client,ticker,expected,registry,today):
    matches={int(r['cik_str']) for r in registry if r['ticker'].upper()==ticker}
    if matches!={expected}:
        raise ValueError(f'{ticker}: registry CIKs {sorted(matches)} differ from configured {expected:010d}; review successor')
    s=submissions(client,expected)
    if int(s['cik'])!=expected or not s.get('name'):
        raise ValueError(f'{ticker}: SEC submissions identity mismatch')
    f=s['filings']['recent']
    periodic=[dict(form=form,filing_date=f['filingDate'][i],accession=f['accessionNumber'][i],period_end=f['reportDate'][i]) for i,form in enumerate(f['form']) if form in PERIODIC and f['filingDate'][i]<=str(today)]
    if not periodic:
        from .fdic_adapter import missing_report
        missing_report(ticker)
        raise ValueError(f'{ticker}: no recent periodic filing')
    transitions=[dict(form=form,filing_date=f['filingDate'][i],accession=f['accessionNumber'][i]) for i,form in enumerate(f['form']) if form in ('8-K12B','8-K12G3','S-4','S-4/A','10-12B') and f['filingDate'][i]<=str(today)]
    result=dict(ticker=ticker,active_cik=f'{expected:010d}',legal_entity_name=s['name'],exchanges=s.get('exchanges',[]),verified_as_of=str(today),status='VERIFIED_ACTIVE',latest_periodic_filing=max(periodic,key=lambda r:r['filing_date']),transition_candidates=transitions,historical_ciks=[])
    t=TRANSITIONS.get(ticker)
    if t:
        if t['successor']!=expected: raise ValueError('Transition successor mismatch')
        old=submissions(client,t['predecessor'])
        if int(old['cik'])!=t['predecessor']: raise ValueError('Predecessor identity mismatch')
        result.update(transition=t,historical_ciks=[f"{t['predecessor']:010d}"],predecessor_name=old['name'])
    return result

def merged_facts(client,identity):
    active=int(identity['active_cik']); ids=[active]+[int(c) for c in identity['historical_ciks']]
    combined=None; accession_ciks={}
    for cik in ids:
        payload=client.company_facts(cik)
        if int(payload['cik'])!=cik: raise ValueError('Company Facts identity mismatch')
        if combined is None:
            combined={'cik':active,'entityName':payload['entityName'],'facts':{}}
        for ns,tags in payload['facts'].items():
            for tag,definition in tags.items():
                target=combined['facts'].setdefault(ns,{}).setdefault(tag,{**{k:deepcopy(v) for k,v in definition.items() if k!='units'},'units':{}})
                for unit,rows in definition['units'].items():
                    dest=target['units'].setdefault(unit,[])
                    seen={json.dumps(r,sort_keys=True) for r in dest}
                    for row in rows:
                        # Do not mix predecessor subsidiary reporting after transition.
                        if cik!=active and row.get('end','9999')>=identity['transition']['effective_date']: continue
                        if cik!=active and row.get('filed','9999')>=identity['transition']['effective_date'] and row.get('end')!=str(date.fromisoformat(identity['transition']['effective_date'])-timedelta(days=1)): continue
                        acc=row.get('accn')
                        if acc: accession_ciks.setdefault(acc,set()).add(cik)
                        key=json.dumps(row,sort_keys=True)
                        if key not in seen: dest.append(deepcopy(row)); seen.add(key)
    return combined,{a:sorted(v) for a,v in accession_ciks.items()}

def annotate(source,accessions):
    if isinstance(source,dict):
        result={k:annotate(v,accessions) for k,v in source.items()}
        acc=source.get('accession') or source.get('accn') or source.get('accession_number')
        if acc in accessions: result['company_facts_ciks']=[f'{c:010d}' for c in accessions[acc]]
        return result
    if isinstance(source,list): return [annotate(v,accessions) for v in source]
    return source
