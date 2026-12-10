from .expansion import ExpansionStore, main, QueryBudgetReached
from .market_v60 import run_market
from .analytics_v70 import run_analytics
from .maintenance_v71 import MARKET_CAP, FINANCIAL_CAP, AUDIT_CAP, monthly_usage


def run(prices_only=False):
    import json
    from pathlib import Path
    from global_core.market_v11 import publish_views, report_coverage
    store=ExpansionStore()
    evidence=Path('pilot-evidence'); evidence.mkdir(exist_ok=True)
    usage=monthly_usage(store)
    (evidence/'monthly_usage_v71.json').write_text(json.dumps(usage,indent=2))
    gib=1024**3
    # Observed project usage guard, not a billing ledger. Stop on incomplete enumeration.
    if usage['status']!='OBSERVED':
        (evidence/'global_v11_summary.json').write_text(json.dumps({'status':'DEFERRED_USAGE_UNAVAILABLE','usage':usage}))
        return
    limit=min(5*gib,max(0,700*gib-usage['observed_bytes']),max(0,23*gib-usage['today_bytes']))
    report={'release':'3.0','status':'RUNNING','query_limit':limit,'usage':usage}
    try:
        if limit<256*1024**2:
            report['status']='DEFERRED_BUDGET';return
        # India acquisition may retire physical tables referenced by old views.
        # Rebind all current views before any holdings extraction.
        store.run_budget=min(limit,128*1024**2)
        publish_views(store)
        # Prioritize mandatory holdings extraction within the existing project budget.
        store.run_budget=min(limit,store.bytes+1024**3)
        from rotation.knowledge import extract
        report["holdings_extraction"]=extract(store,evidence,india_only=True)
        # Refresh memberships independently of price downloads, using daily checkpoints.
        for global_scope in (True, False):
            store.run_budget=min(limit,store.bytes+512*1024**2)
            run_market(store,global_scope=global_scope,holdings_only=True)
        store.run_budget=min(limit,store.bytes+1024**3)
        report['international_holdings_extraction']=extract(store,evidence,usa_only=True)
        store.run_budget=min(limit,store.bytes+MARKET_CAP)
        run_market(store,global_scope=True,prices_only=True)
        store.run_budget=min(limit,store.bytes+gib)
        run_market(store,prices_only=True)
        store.run_budget=min(limit,store.bytes+128*1024**2)
        publish_views(store)
        store.run_budget=min(limit,store.bytes+384*1024**2)
        from rotation.v30 import acquire
        try:
            if not prices_only:acquire(store)
        except Exception as exc: report["supplemental_acquisition_error"]=str(exc)
        store.run_budget=min(limit,store.bytes+512*1024**2)
        from rotation.pipeline import run as run_rotation
        try:
            report["rotation_rows"]=run_rotation(store)
        except QueryBudgetReached as exc:
            report["rotation_deferred"]=str(exc)
        if prices_only:
            report["status"]="MARKET_SWEEP_EXECUTED";return
        store.run_budget=min(limit,store.bytes+2304*1024**2)
        store.financial_soft_budget=store.run_budget
        main(store)
        store.run_budget=limit
        report_coverage(store)
        store.run_budget=limit
        run_analytics(store)
        report['status']='SWEEP_EXECUTED'
    except QueryBudgetReached as exc:
        report.update(status='RESUME_REQUIRED',error=str(exc))
    except Exception as exc:
        report.update(status='FAILED',error=str(exc));raise
    finally:
        report['query_bytes_accounted']=store.bytes
        (evidence/'global_v11_summary.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':run()
