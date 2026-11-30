"""Conservative secondary-source recovery; exact fiscal dates, no adjusted EPS."""
from decimal import Decimal, InvalidOperation
from datetime import date
from collections import Counter
from .industry import applicable, EXTENSIONS
from .expanded import CATALOG, SKIP
from fundamentals.normalize import TAGS

# Restrict publication to explicit statement labels with compatible definitions.
MAP = {
 'income_stmt': {'Basic EPS':'eps_basic','Diluted EPS':'eps_diluted','Basic Average Shares':'weighted_average_basic','Diluted Average Shares':'weighted_average_diluted','Net Income Common Stockholders':'common_net_income','Pretax Income':'pretax_income','Tax Provision':'income_tax','Total Revenue':'revenue','Cost Of Revenue':'cost_of_revenue','Net Interest Income':'net_interest_income'},
 'balance_sheet': {'Total Non Current Liabilities Net Minority Interest':'liabilities_noncurrent','Goodwill':'goodwill','Total Equity Gross Minority Interest':'equity_including_nci','Minority Interest':'noncontrolling_interest'},
 'cashflow': {'Operating Cash Flow':'operating_cash_flow','Investing Cash Flow':'investing_cash_flow','Financing Cash Flow':'financing_cash_flow','Effect Of Exchange Rate Changes':'fx_cash_effect'},
}
# Only these unambiguous statement fields may fill gaps automatically.
FILL = {'eps_basic','eps_diluted','weighted_average_basic','weighted_average_diluted','common_net_income','pretax_income','income_tax','goodwill'}

def validated_gap(metric, val, metrics):
    """Only accept independently supported accounting identities."""
    def get(name):
        v=metrics.get(name)
        return Decimal(str(v)) if v is not None else None
    rules={'liabilities_noncurrent':('liabilities','current_liabilities'),
           'equity_including_nci':('assets','liabilities'),
           'cost_of_revenue':('revenue','gross_profit')}
    if metric not in rules: return False
    a,b=map(get,rules[metric])
    # Equity residual alone cannot distinguish temporary equity.
    if metric=='equity_including_nci': return False
    return a is not None and b is not None and val>=0 and a-b==val


def recover(rows, stock, ticker, industry, today):
    candidates={m for m in (set(TAGS)|set(CATALOG)|set(EXTENSIONS.get(industry,{})))-SKIP if applicable(industry,m)}
    def coverage():
        return sum(r['metrics'].get(m) is not None for r in rows for m in candidates)
    eligible=len(rows)*len(candidates); covered_before=coverage()
    events=[]; errors=[]; unmatched=[]; before=sum(len([v for v in r['metrics'].values() if v is not None]) for r in rows)
    for kind in ('annual','quarterly'):
        for statement, mapping in MAP.items():
            attr=('quarterly_' if kind=='quarterly' else '')+statement
            try:
                frame=getattr(stock,attr)
                if frame.empty: errors.append({'statement':attr,'error':'EMPTY'}); continue
                for r in rows:
                    if r['period_type']!=kind: continue
                    end=r['period_end']; columns=[c for c in frame.columns if str(c)[:10]==end and end<=str(today)]
                    if len(columns)!=1:
                        unmatched.append(dict(statement=attr,period_end=end,available_dates=[str(c)[:10] for c in frame.columns]))
                        continue
                    for label,metric in mapping.items():
                        if not applicable(industry,metric) or label not in frame.index: continue
                        try: val=Decimal(str(frame.loc[label,columns[0]]))
                        except (InvalidOperation,ValueError,TypeError): continue
                        if not val.is_finite() or (metric.startswith('weighted_average') and val<=0): continue
                        old=r['metrics'].get(metric)
                        event=dict(ticker=ticker,period_type=kind,period_end=end,metric=metric,yahoo_value=str(val),sec_value=str(old) if old is not None else None,statement=attr,field=label)
                        if old is not None:
                            event['status']='MATCH' if Decimal(str(old))==val else 'CONFLICT'
                        elif metric in FILL or validated_gap(metric,val,r['metrics']):
                            r['metrics'][metric]=val
                            r['metric_sources'][metric]=dict(method='RECOVERED_YAHOO',source='YAHOO_FINANCE',ticker=ticker,statement=attr,field=label,period_end=end,period_type=kind,retrieved_as_of=str(today),independent_validation='ACCOUNTING_IDENTITY' if metric not in FILL else 'PENDING')
                            event['status']='RECOVERED_YAHOO'
                        else: event['status']='REVIEW_REQUIRED'
                        events.append(event)
            except Exception as exc: errors.append({'statement':attr,'error':type(exc).__name__})
    after=sum(len([v for v in r['metrics'].values() if v is not None]) for r in rows)
    return dict(ticker=ticker,before=before,after=after,eligible=eligible,covered_before=covered_before,covered_after=coverage(),counts=dict(Counter(e['status'] for e in events)),events=events,errors=errors,unmatched_periods=unmatched)
