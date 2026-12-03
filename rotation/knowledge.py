"""Warehouse extraction using existing physical tables, no schema migration."""
import pandas as pd
from pathlib import Path

def extract(store,path):
    ref=lambda n:store.ref('ind_current_'+n)
    sql=f'''WITH events AS (SELECT e.company_id,s.index_id,s.observed,e.present FROM {ref('ft_index_event')} e JOIN {ref('ft_index_snapshot')} s ON s.id=e.snapshot_id WHERE s.status='COMPLETE' QUALIFY ROW_NUMBER() OVER(PARTITION BY e.company_id,s.index_id ORDER BY s.id DESC)=1), classification AS (SELECT e.company_id,d.name industry FROM {ref('ft_classification_event')} e JOIN {ref('ft_index_snapshot')} s ON s.id=e.snapshot_id JOIN {ref('dm_industry')} d ON d.id=e.industry_id WHERE s.status='COMPLETE' QUALIFY ROW_NUMBER() OVER(PARTITION BY e.company_id ORDER BY s.id DESC)=1) SELECT c.symbol,c.name,c.isin,COALESCE(cl.industry,c.industry) industry,i.code index_code,i.name index_name,i.category,e.observed as_of,IF(i.category='SECTOR',i.name,NULL) sector FROM {ref('dm_company')} c LEFT JOIN classification cl ON cl.company_id=c.id LEFT JOIN events e ON e.company_id=c.id AND e.present=1 LEFT JOIN {ref('dm_index')} i ON i.id=e.index_id'''
    queries={'india_membership':sql,'india_holding_prices':f'''SELECT c.symbol ticker,p.trading_date date,p.adjusted_close price FROM {ref('ft_company_daily_price')} p JOIN {ref('dm_company')} c ON c.id=p.entity_id WHERE p.adjusted_close>0 AND CAST(p.trading_date AS DATE)>=DATE_SUB(CURRENT_DATE(),INTERVAL 1827 DAY) QUALIFY ROW_NUMBER() OVER(PARTITION BY c.symbol,p.trading_date ORDER BY p.retrieved DESC,p.source)=1''','usa_holding_prices':f'''SELECT i.ticker,p.trading_date date,p.adjusted_close price FROM {store.ref('v52_ft_daily_price')} p JOIN {store.ref('v52_dm_instrument')} i USING(instrument_id) WHERE p.adjusted_close>0 AND p.trading_date>=DATE_SUB(CURRENT_DATE(),INTERVAL 550 DAY) QUALIFY COUNT(*) OVER(PARTITION BY i.ticker,p.trading_date)=1'''}
    report={}
    for name,q in queries.items():
        try:
            rows=store.q(q)[0];f=pd.DataFrame([dict(r.items()) for r in rows]);f.to_csv(Path(path)/('kg_'+name+'.csv.gz'),index=False,compression='gzip');report[name]=len(f)
        except Exception as e:report[name]=str(e)
    return report
