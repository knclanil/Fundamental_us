"""Conservative exact-duration Q4 recovery. Estimates are not published."""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP


def recover_q4(payload, rows, today, ticker):
    from .expanded import CATALOG, pick, INSTANT
    from .industry import EXTENSIONS
    from .universe import UNIVERSE
    from fundamentals.normalize import TAGS, INSTANT as CORE_INSTANT
    catalog = {**CATALOG, **EXTENSIONS.get(UNIVERSE.get(ticker,(0,''))[1],{})}
    flows = {n:(tag,) for n,(tag,g,u) in catalog.items() if g in ('income_statement','cash_flow') and u=='USD' and n not in INSTANT|{'beginning_cash','cash_flow_net_income'}}
    flows.update({n:tuple(tags) for n,tags in TAGS.items() if n not in CORE_INSTANT and not n.startswith('eps_')})
    by={(r['fiscal_year'],r['fiscal_period']):r for r in rows}
    for (year,q),r in by.items():
        if q!='Q4': continue
        annual=by.get((year,'FY')); prev=by.get((year,'Q3'))
        if not annual or not prev or annual['period_end']!=r['period_end']: continue
        end=r['period_end']; prior=prev['period_end']; m=r['metrics']; s=r['metric_sources']
        start=(date.fromisoformat(prior)+timedelta(days=1)).isoformat()
        if not 70 <= (date.fromisoformat(end)-date.fromisoformat(prior)).days <=110: continue
        for n in CORE_INSTANT|INSTANT|{n for n,(_,g,_) in catalog.items() if g=='balance_sheet'}:
            if annual['metrics'].get(n) is not None and annual['metric_sources'].get(n):
                if m.get(n) is not None and annual['metric_sources'][n].get('method')=='RECOVERED_YAHOO': continue
                m[n]=annual['metrics'][n]; s[n]=annual['metric_sources'][n]
        for n,tags in flows.items():
            if m.get(n) is not None: continue
            for tag in tags:
                # Derive the fiscal start from an actual annual fact, not a calendar guess.
                from .recover_quarterly_metrics import facts
                starts={f['start'] for f in facts(payload,tag) if f.get('end')==end and f.get('start') and f.get('form')=='10-K' and f.get('filed','9999')<=str(today) and 350<= (date.fromisoformat(end)-date.fromisoformat(f['start'])).days+1<=380}
                if len(starts)!=1: continue
                fy_start=starts.pop()
                a=pick(payload,tag,'USD',end,fy_start,today); b=pick(payload,tag,'USD',prior,fy_start,today)
                if not a or not b or a['form']!='10-K' or b['form']!='10-Q' or b['filed']>a['filed']: continue
                v=Decimal(str(a['val']))-Decimal(str(b['val']))
                m[n]=v; s[n]=dict(method='fy_minus_9m',tag=tag,annual=a,nine_month=b,start=start,end=end,quality='DERIVED'); break
        if m.get('beginning_cash') is None and prev['metrics'].get('ending_cash') is not None and prev['metric_sources'].get('ending_cash'):
            m['beginning_cash']=prev['metrics']['ending_cash']; s['beginning_cash']=dict(method='prior_closing_cash',previous=prev['metric_sources']['ending_cash'])
        # Only calculate basic EPS from explicit common earnings and reported shares.
        # Diluted numerator and estimated shares require separate review.
        if m.get('eps_basic') is None:
            earnings=m.get('common_net_income'); shares=m.get('weighted_average_basic')
            es=s.get('common_net_income',{}); ss=s.get('weighted_average_basic',{})
            if earnings is not None and shares is not None and shares>0 and es.get('method')=='reported' and ss.get('method')=='reported' and es.get('accn') and es.get('accn')==ss.get('accn') and es.get('start')==ss.get('start')==start and es.get('end')==ss.get('end')==end:
                m['eps_basic']=(Decimal(str(earnings))/Decimal(str(shares))).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
                s['eps_basic']=dict(method='derived_basic_eps',earnings=es,shares=ss,quality='DERIVED')
