from .expansion import ExpansionStore, main, RUN_BUDGET
from .market_v60 import run_market
from .analytics_v70 import run_analytics
from .maintenance_v71 import MARKET_CAP, FINANCIAL_CAP, AUDIT_CAP, monthly_usage


def run():
    store=ExpansionStore()
    import json
    from pathlib import Path
    evidence=Path("pilot-evidence"); evidence.mkdir(exist_ok=True)
    (evidence/"monthly_usage_v71.json").write_text(json.dumps(monthly_usage(store),indent=2))
    store.run_budget=MARKET_CAP
    run_market(store)
    store.run_budget=FINANCIAL_CAP
    store.financial_soft_budget=FINANCIAL_CAP
    main(store)
    store.run_budget=AUDIT_CAP
    run_analytics(store)

if __name__=='__main__':run()
