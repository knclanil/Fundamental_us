import pandas as pd
from rotation.correlation_sources import load_benchmarks, registry
class Reader:
    def read(self,ref,m,path,columns):return m['files'][path]
def test_size_fallback():
    for scope,category,tickers in [('USA','asset',['SPY','IJH','IWM']),('India','benchmark',['NIFTY_100','NIFTY_MIDCAP_150','NIFTY_SMALLCAP_250'])]:
        m={'files':{f'{scope}/{category}/daily-2026.parquet':pd.DataFrame({'ticker':tickers,'date':['2026-12-09']*3,'price':[100,101,102]})}}
        d,n=load_benchmarks(Reader(),None,m,scope,'factor');assert set(d.ticker)==set(tickers);assert set(tickers)<=set(n)
def test_sector():
    for scope in ['USA','India','Global']:
        tickers=list(registry(scope,'sector'));assert tickers
        m={'files':{f'{scope}/sector/daily-2026.parquet':pd.DataFrame({'ticker':tickers,'date':['2026-12-09']*len(tickers),'price':100})}}
        d,n=load_benchmarks(Reader(),None,m,scope,'sector');assert set(d.ticker)==set(tickers)
