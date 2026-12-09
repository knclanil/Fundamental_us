"""Conservative candidate readiness, not validated financial ratios."""
import csv
from collections import defaultdict

# Exact source labels; no fuzzy matching or substitution of average shares for outstanding.
METRICS = {
 'revenue': ('revenue','Total Revenue','PNL'),
 'net_income': ('net_income','Net Income','PNL'),
 'operating_income': ('operating_income','Operating Income','PNL'),
 'assets': ('assets','Total Assets','BS'),
 'equity': ('equity','Stockholders Equity','BS'),
 'cash': ('cash','Cash And Cash Equivalents','BS'),
 'ocf': ('operating_cash_flow','Operating Cash Flow','CF'),
 'capex': ('capex','Capital Expenditure','CF'),
 'current_assets': ('current_assets','Current Assets','BS'),
 'current_liabilities': ('current_liabilities','Current Liabilities','BS'),
}
REQUIREMENTS={'revenue_growth':('revenue',),'net_margin':('revenue','net_income'),
 'operating_margin':('revenue','operating_income'),'free_cash_flow':('ocf','capex'),
 'current_ratio':('current_assets','current_liabilities'),'return_on_equity':('net_income','equity'),
 'return_on_assets':('net_income','assets')}

def write(out,name,rows,fields):
    with (out/(name+'.csv')).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)

def summarize(out,report):
    required={'v52_us_coverage','india_coverage','us_holdings_mapping','india_holdings_mapping'}
    report['required_checks_present']=required <= report['checks'].keys()
    report['missing_required_checks']=sorted(required-report['checks'].keys())
    readiness=[]; mappings=[]
    for market,source,holding in [('USA','v52_us_coverage','us_holdings_mapping'),('India','india_coverage','india_holdings_mapping')]:
        if report['checks'].get(source,{}).get('status')!='OK': continue
        with (out/(source+'.csv')).open() as f: rows=list(csv.DictReader(f))
        fields=list(rows[0]) if rows else ['report_type']
        for kind in ('metric','integrity','company_metric'):
            write(out,source+'_'+kind,[r for r in rows if r['report_type']==kind],fields)
        available=defaultdict(set); companies=defaultdict(set)
        for r in rows:
            if r['report_type']!='company_metric' or int(r['valid_cells'])==0: continue
            freq=r['frequency']; cid=r['company_id']; companies[freq].add(cid)
            for key,(us,ind,statement) in METRICS.items():
                if r['unit']==('USD' if market=='USA' else 'INR') and r['metric']==(us if market=='USA' else ind) and (market=='USA' or r['statement']==statement):
                    if key=='revenue' and int(r['valid_cells'])>=2: available[freq,cid].add('revenue_history')
                    available[freq,cid].add(key)
        for freq,ids in companies.items():
            for name,metrics in REQUIREMENTS.items():
                needed=set(metrics)|({'revenue_history'} if name=='revenue_growth' else set())
                n=sum(needed<=available[freq,cid] for cid in ids)
                readiness.append(dict(market=market,frequency=freq,analysis=name,candidate_companies=n,companies_with_valid_facts=len(ids),status='CANDIDATE_ONLY'))
        if report['checks'].get(holding,{}).get('status')=='OK':
            covered=set().union(*companies.values()); groups=defaultdict(set)
            with (out/(holding+'.csv')).open() as f:
                for r in csv.DictReader(f):
                    groups[r['portfolio_id']].add((r['ticker'],r['company_id']))
            for portfolio,pairs in groups.items():
                mappings.append(dict(market=market,portfolio_id=portfolio,tickers=len({t for t,c in pairs}),matched_tickers=len({t for t,c in pairs if c}),financially_covered_tickers=len({t for t,c in pairs if c in covered})))
    write(out,'financial_readiness',readiness,['market','frequency','analysis','candidate_companies','companies_with_valid_facts','status'])
    write(out,'holdings_coverage',mappings,['market','portfolio_id','tickers','matched_tickers','financially_covered_tickers'])
    expected=['income_statement_annual','income_statement_quarterly','balance_sheet_annual','balance_sheet_quarterly','cash_flow_annual','cash_flow_quarterly','financial_latest','financial_ttm','financial_ratios','company_daily_prices']
    tables={t['name']:t for t in report['tables']}
    report['view_review']=[dict(name='v52_vw_'+n,status='DEFINITION_CAPTURED_NOT_VALIDATED' if tables.get('v52_vw_'+n,{}).get('view_query') else 'MISSING_DEFINITION') for n in expected]
    report['readiness_limitations']=['Candidate counts do not establish same-period alignment, consecutive periods, freshness, sign conventions or denominator validity.','Valuation and point-in-time readiness not established. Retrieval dates are not filing dates.','Duplicate cells include identical repeated links; conflicting values excluded from valid-cell counts.','View definitions captured for review; numerical reconciliation not performed.']
