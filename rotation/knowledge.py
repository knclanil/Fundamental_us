"""Warehouse extraction using existing physical tables, no schema migration."""
import pandas as pd
from pathlib import Path

def extract(store,path,india_only=False,usa_only=False):
    import json, os
    path=Path(path); path.mkdir(parents=True,exist_ok=True)
    ref=lambda n:store.ref('ind_current_'+n)
    from .dashboard_model import INDIA_SIZE_FACTORS
    size_codes=','.join("'"+c+"'" for c in INDIA_SIZE_FACTORS)
    size_names=' '.join("WHEN '"+c+"' THEN '"+n+"'" for c,n in INDIA_SIZE_FACTORS.items())
    sql=f'''WITH events AS (SELECT e.company_id,s.index_id,s.observed,e.present FROM {ref('ft_index_event')} e JOIN {ref('ft_index_snapshot')} s ON s.id=e.snapshot_id WHERE s.status='COMPLETE' QUALIFY ROW_NUMBER() OVER(PARTITION BY e.company_id,s.index_id ORDER BY s.observed DESC,s.id DESC)=1) SELECT c.symbol,c.name,c.isin,c.industry,i.code index_code,CASE i.code {size_names} ELSE i.name END index_name,IF(i.code IN ({size_codes}),'FACTOR',i.category) category,e.observed as_of,IF(UPPER(i.category)='SECTOR',i.name,NULL) sector FROM events e JOIN {ref('dm_company')} c ON c.id=e.company_id JOIN {ref('dm_index')} i ON i.id=e.index_id WHERE e.present=1 AND (UPPER(i.category) IN ('SECTOR','FACTOR') OR i.code IN ({size_codes}))'''
    queries={'india_membership':sql,'india_holding_prices':f'''WITH members AS ({sql}) SELECT c.symbol ticker,p.trading_date date,p.adjusted_close price,p.high,p.low,p.close,p.volume FROM {ref('ft_company_daily_price')} p JOIN {ref('dm_company')} c ON c.id=p.entity_id WHERE c.symbol IN (SELECT symbol FROM members) AND p.adjusted_close>0 AND CAST(p.trading_date AS DATE)>=DATE_SUB(CURRENT_DATE(),INTERVAL 1827 DAY) QUALIFY ROW_NUMBER() OVER(PARTITION BY c.symbol,p.trading_date ORDER BY p.retrieved DESC,p.source)=1''','usa_holding_prices':f'''WITH bars AS (SELECT DISTINCT i.ticker,p.instrument_id,p.trading_date date,p.adjusted_close price,p.high,p.low,p.close,p.volume FROM {store.ref('v52_ft_daily_price')} p JOIN {store.ref('v52_dm_instrument')} i USING(instrument_id) WHERE p.adjusted_close>0 AND p.trading_date>=DATE_SUB(CURRENT_DATE(),INTERVAL 1827 DAY)) SELECT * EXCEPT(instrument_id) FROM bars QUALIFY COUNT(*) OVER(PARTITION BY ticker,date)=1'''}
    queries['usa_portfolios']=f"SELECT h.portfolio_id,h.as_of,h.ticker,h.name,h.location,h.exchange,h.asset_class,h.sector,e.category,e.fund_name FROM {store.ref('ft_etf_holdings')} h JOIN (SELECT portfolio_id,as_of,checksum FROM {store.ref('ft_etf_holdings_snapshot')} QUALIFY ROW_NUMBER() OVER(PARTITION BY portfolio_id ORDER BY as_of DESC,retrieved_at DESC,checksum DESC)=1) s USING(portfolio_id,as_of,checksum) JOIN {store.ref('dm_etf')} e USING(portfolio_id)"
    report={}
    for name in ("india_membership","india_holding_prices","usa_portfolios","usa_holding_prices"):
        q=queries[name]
        if india_only and name.startswith("usa_"):continue
        if usa_only and not name.startswith("usa_"):continue
        target=path/("kg_"+name+".csv.gz")
        try:
            if name=='india_holding_prices' and isinstance(report.get('india_membership'),int):
                members=pd.read_csv(path/'kg_india_membership.csv.gz',dtype={'symbol':str})
                symbols=','.join(json.dumps(x,ensure_ascii=True) for x in sorted(set(members.symbol.dropna())))
                if symbols:q=q.replace(f'WITH members AS ({sql}) ','').replace('SELECT symbol FROM members',symbols)
            rows=store.q(q)[0];f=pd.DataFrame([dict(r.items()) for r in rows])
            if f.empty:raise ValueError("No rows returned")
            if name=='india_membership':
                f=f.dropna(subset=['isin','symbol','index_code']).drop_duplicates(['isin','index_code'])
                size=f[f.index_code.isin(INDIA_SIZE_FACTORS)]
                conflicts=set(size.loc[size.duplicated('isin',keep=False),'isin'])
                if conflicts:
                    f=f[~(f.index_code.isin(INDIA_SIZE_FACTORS)&f['isin'].isin(conflicts))]
                (path/'india_size_coverage.json').write_text(json.dumps({'conflicting_isins':sorted(conflicts),'counts':{c:int(f.index_code.eq(c).sum()) for c in INDIA_SIZE_FACTORS}},indent=2))
                if f.empty:raise ValueError('No valid memberships')
            tmp=target.with_suffix('.tmp');f.to_csv(tmp,index=False,compression='gzip');os.replace(tmp,target);report[name]=len(f)
        except Exception as e:
            report[name]=str(e)
            # A failed repeat must not erase a successful extraction in this run.
    (path/("international_holdings_extraction.json" if usa_only else "holdings_extraction.json")).write_text(json.dumps(report,indent=2))
    if not india_only and isinstance(report.get("usa_portfolios"),int) and isinstance(report.get("usa_holding_prices"),int):
        from .usa_price_coverage import coverage
        from .international_holdings import memberships
        mem=memberships(pd.read_csv(path/"kg_usa_portfolios.csv.gz",dtype={"ticker":str}),"USA")
        bars=pd.read_csv(path/"kg_usa_holding_prices.csv.gz",dtype={"ticker":str})
        detail=coverage(mem,bars)
        detail.to_csv(path/"usa_price_coverage.csv",index=False)
    return report
