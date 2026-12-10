"""Independent, bounded USA price refresh. Warehouse dates are the durable checkpoint."""
import json, os, time, hashlib
from datetime import datetime, timedelta, timezone
from pathlib import Path
from .expansion import ExpansionStore, QueryBudgetReached
from .maintenance_v71 import monthly_usage
from .price_recovery import acquire_prices
from .run import TABLES


def plan(rows, target):
    """Only unambiguous USD instrument identities; oldest first."""
    from collections import Counter
    ids=Counter(r[0] for r in rows); tickers=Counter(r[1] for r in rows)
    eligible=[]; ambiguous=[]
    for instrument,ticker,currency,last in rows:
        if not ticker or currency!='USD' or ids[instrument]!=1 or tickers[ticker]!=1:
            ambiguous.append(str(ticker)); continue
        if last is None or last<target: eligible.append((instrument,ticker,last))
    return sorted(eligible,key=lambda r:(r[2] is not None,r[2] or target,r[1])), ambiguous


def target_session():
    import exchange_calendars as xc
    import pandas as pd
    cal=xc.get_calendar('XNYS'); now=pd.Timestamp.now(tz='UTC')
    session=cal.date_to_session(now.date(),direction='previous')
    if now<cal.session_close(session)+pd.Timedelta(minutes=60): session=cal.previous_session(session)
    return session.date()


def refresh(store, target, fetch, limit=600, minutes=40):
    rows=store.q(f'''SELECT i.instrument_id,i.ticker,i.currency,MAX(p.trading_date) FROM {store.ref('dm_instrument')} i LEFT JOIN {store.ref('ft_daily_price')} p ON i.instrument_id=p.instrument_id AND p.trading_date<=DATE '{target}' AND p.adjusted_close>0 GROUP BY 1,2,3''')[0]
    pending, ambiguous=plan(rows,target)
    # Rotate a minority of attempts to avoid permanent failures monopolizing the queue.
    head=min(len(pending),max(1,limit//2))
    salt=datetime.now(timezone.utc).strftime("%Y-%m-%d-%H")
    pending=pending[:head]+sorted(pending[head:],key=lambda r:hashlib.sha256((salt+r[1]).encode()).digest())
    report=dict(target=str(target),mapped=len(rows),stale_before=len(pending),ambiguous=ambiguous,updated=[],errors={},status='RUNNING')
    path=Path('pilot-evidence/usa_daily_price_refresh.json');path.parent.mkdir(exist_ok=True)
    deadline=time.monotonic()+minutes*60
    try:
        for offset in range(0,min(limit,len(pending)),100):
            if time.monotonic()>=deadline:break
            data={n:[] for n in TABLES}; done=[]
            for instrument,ticker,last in pending[offset:min(offset+100,limit)]:
                if time.monotonic()>=deadline:break
                try:
                    # Full existing two-year vendor window preserves adjustment consistency.
                    prices,actions=fetch(ticker,target-timedelta(days=731),target+timedelta(days=1),instrument)
                    prices=[p for p in prices if p['trading_date']<=str(target)]
                    actions=[a for a in actions if a['event_date']<=str(target)]
                    if not any(p['trading_date']==str(target) for p in prices):raise ValueError('Target session absent from provider response')
                    data['ft_daily_price'].extend(prices);data['ft_corporate_action'].extend(actions);done.append(ticker)
                except Exception as exc:report['errors'][ticker]=f'{type(exc).__name__}: {exc}'[:300]
            if done:
                store.storage_guard();store.merge_batch_atomic(data);report['updated'].extend(done)
            path.write_text(json.dumps(report,indent=2))
        report['status']='COMPLETE' if len(report['updated'])==len(pending) and not ambiguous else 'PARTIAL'
    except QueryBudgetReached as exc:report.update(status='BUDGET_DEFERRED',reason=str(exc))
    except Exception as exc:report.update(status='FAILED',reason=str(exc));raise
    finally:
        report['stale_remaining']=len(pending)-len(report['updated']);report['query_bytes']=store.bytes
        path.write_text(json.dumps(report,indent=2))
    return report


def main():
    import yfinance as yf
    store=ExpansionStore();usage=monthly_usage(store);gib=1024**3
    if usage['status']!='OBSERVED':raise RuntimeError('Cannot verify project query usage')
    store.run_budget=min(gib,max(0,700*gib-usage['observed_bytes']),max(0,23*gib-usage['today_bytes']))
    if store.run_budget<128*1024**2:raise RuntimeError('Insufficient query budget for price refresh')
    def fetch(ticker,start,end,instrument):
        return acquire_prices(yf.Ticker(ticker.replace('.','-')),start,end,instrument)
    report=refresh(store,target_session(),fetch,limit=max(1,min(3000,int(os.getenv('USA_PRICE_REFRESH_LIMIT','600')))))

    if report['status']!='COMPLETE':print(f"::warning::USA price recovery {report['status']}: {report['stale_remaining']} stale instruments remain")

if __name__=='__main__':main()
