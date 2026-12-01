from .expansion import ExpansionStore, main
from .market_v60 import run_market

def run():
    store=ExpansionStore()
    run_market(store)
    main(store)

if __name__=='__main__':run()
