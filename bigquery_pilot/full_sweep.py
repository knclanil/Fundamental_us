from .expansion import ExpansionStore, main, RUN_BUDGET
from .market_v60 import run_market
from .analytics_v70 import run_analytics


def run():
    store=ExpansionStore()
    store.run_budget=1024**3
    run_market(store)
    store.run_budget=RUN_BUDGET
    store.financial_soft_budget=3*1024**3
    main(store)
    run_analytics(store)

if __name__=='__main__':run()
