"""Global analytical interfaces; no new international fundamental acquisition."""
from .market_registry import exposures
from .india_store import Warehouse


def definitions(store, state):
    d=store.dataset
    def ref(n): return f'`{d}.{n}`'
    for name, entry in state['tables'].items():
        yield 'ind_current_'+name, f"SELECT * FROM `{entry['target']}`"
    import json
    yield 'global_exposure_registry', 'SELECT * FROM UNNEST(['+','.join(
        'STRUCT('+json.dumps(r['ticker'])+' AS ticker,'+json.dumps('global_'+r['category'])+' AS category,'+json.dumps(r['label'],ensure_ascii=False)+' AS label,'+json.dumps(r['benchmark'])+' AS benchmark)' for r in exposures())+'])'
    p=ref('ft_asset_daily_price'); a=ref('dm_market_asset')
    yield 'global_rotation_daily', f'''WITH aligned AS (
      SELECT p.ticker,p.trading_date,p.adjusted_close,SAFE_DIVIDE(p.adjusted_close,b.adjusted_close) relative
      FROM {p} p JOIN {p} b USING(trading_date)
      WHERE b.ticker='ACWI' AND p.adjusted_close>0 AND b.adjusted_close>0
      AND p.ticker IN (SELECT ticker FROM {ref('global_exposure_registry')})),
      lagged AS (SELECT *, LAG(relative,63) OVER w rel63,LAG(adjusted_close,21) OVER w p21,
      LAG(adjusted_close,63) OVER w p63,LAG(adjusted_close,126) OVER w p126,LAG(adjusted_close,252) OVER w p252
      FROM aligned WINDOW w AS (PARTITION BY ticker ORDER BY trading_date)),
      strength AS (SELECT *,100*SAFE_DIVIDE(relative,rel63) rs FROM lagged),
      momentum AS (SELECT *,100*SAFE_DIVIDE(rs,LAG(rs,21) OVER(PARTITION BY ticker ORDER BY trading_date)) rm FROM strength)
      SELECT a.category,m.*,SAFE_DIVIDE(adjusted_close,p21)-1 return_1m,SAFE_DIVIDE(adjusted_close,p63)-1 return_3m,
      SAFE_DIVIDE(adjusted_close,p126)-1 return_6m,SAFE_DIVIDE(adjusted_close,p252)-1 return_1y,
      CASE WHEN rs IS NULL OR rm IS NULL THEN 'INSUFFICIENT_HISTORY' WHEN rs>=100 AND rm>=100 THEN 'LEADING' WHEN rs>=100 THEN 'WEAKENING' WHEN rm>=100 THEN 'IMPROVING' ELSE 'LAGGING' END quadrant
      FROM momentum m JOIN {ref('global_exposure_registry')} a USING(ticker)'''
    yield 'global_rotation_current', f'''SELECT * FROM {ref('global_rotation_daily')} QUALIFY ROW_NUMBER() OVER(PARTITION BY category,ticker ORDER BY trading_date DESC)=1'''
    yield 'global_holdings_current', f'''SELECT h.*,e.category,e.fund_name FROM {ref('ft_etf_holdings')} h
      JOIN (SELECT portfolio_id,as_of,checksum FROM {ref('ft_etf_holdings_snapshot')} QUALIFY ROW_NUMBER() OVER(PARTITION BY portfolio_id ORDER BY as_of DESC,retrieved_at DESC,checksum DESC)=1) s USING(portfolio_id,as_of,checksum)
      JOIN {ref('dm_etf')} e USING(portfolio_id) WHERE STARTS_WITH(e.category,'global_')'''
    yield 'global_holdings_mapped', f'''WITH us AS (SELECT REPLACE(UPPER(src.ticker),'.','-') ticker,MIN(src.company_id) company_id FROM {ref('v52_dm_instrument')} src GROUP BY 1 HAVING COUNT(DISTINCT src.company_id)=1),
      ind AS (SELECT REGEXP_REPLACE(UPPER(src.ticker),r'\\.(NS|BO)$','') ticker,MIN(src.company_id) company_id FROM {ref('ind_current_dm_ticker')} src GROUP BY 1 HAVING COUNT(DISTINCT src.company_id)=1)
      SELECT h.*,CASE WHEN u.company_id IS NOT NULL THEN 'USA' WHEN i.company_id IS NOT NULL THEN 'INDIA' END company_region,
      COALESCE(u.company_id,i.company_id) company_id,
      CASE WHEN UPPER(h.asset_class)!='EQUITY' THEN 'NON_EQUITY' WHEN u.company_id IS NOT NULL OR i.company_id IS NOT NULL THEN 'PROVISIONAL_TICKER_MATCH' WHEN h.location IN ('United States','India') THEN 'UNRESOLVED' ELSE 'OUT_OF_SCOPE' END mapping_status
      FROM {ref('global_holdings_current')} h LEFT JOIN us u ON h.location='United States' AND UPPER(h.asset_class)='EQUITY' AND REPLACE(UPPER(h.ticker),'.','-')=u.ticker AND UPPER(h.exchange) IN ('NASDAQ','NEW YORK STOCK EXCHANGE','NYSE','NYSE AMERICAN','NASDAQ GLOBAL SELECT MARKET','NASDAQ GLOBAL MARKET')
      LEFT JOIN ind i ON h.location='India' AND UPPER(h.asset_class)='EQUITY' AND UPPER(h.ticker)=i.ticker AND UPPER(h.exchange) IN ('NATIONAL STOCK EXCHANGE OF INDIA','NATIONAL STOCK EXCHANGE OF INDIA LTD','NATIONAL STOCK EXCHANGE','NSE')'''
    yield 'global_holdings_mapping_coverage', f'''SELECT portfolio_id,as_of,COUNT(*) holdings,COUNTIF(company_id IS NOT NULL) mapped_rows,COUNT(DISTINCT IF(company_region='USA',company_id,NULL)) usa_companies,COUNT(DISTINCT IF(company_region='INDIA',company_id,NULL)) india_companies,COUNTIF(mapping_status='UNRESOLVED') unresolved_rows,COUNTIF(weight_pct IS NULL) missing_weights,SUM(weight_pct) total_weight_pct,SUM(IF(company_region='USA',weight_pct,0)) usa_mapped_weight_pct,SUM(IF(company_region='INDIA',weight_pct,0)) india_mapped_weight_pct FROM {ref('global_holdings_mapped')} GROUP BY 1,2'''


def publish_views(store):
    warehouse=Warehouse(); state=warehouse.manifest(); warehouse.check_state(state)
    for name,sql in definitions(store,state):
        try:
            store.q(f'CREATE OR REPLACE VIEW `{store.dataset}.{name}` AS {sql}')
        except Exception as exc:
            exc.add_note(f'View publication failed: {name}')
            raise


def report_coverage(store):
    import json
    from pathlib import Path
    rows,_=store.q(f"SELECT * FROM `{store.dataset}.global_holdings_mapping_coverage` ORDER BY portfolio_id")
    funds,_=store.q(f"SELECT portfolio_id,category,fund_name FROM `{store.dataset}.dm_etf` ORDER BY portfolio_id")
    rotations,_=store.q(f"SELECT category,ticker,trading_date,quadrant FROM `{store.dataset}.global_rotation_current` ORDER BY category,ticker")
    Path('pilot-evidence/global_coverage_v112.json').write_text(json.dumps(dict(coverage=[dict(r.items()) for r in rows],funds=[dict(r.items()) for r in funds],rotation=[dict(r.items()) for r in rotations]),default=str,indent=2))
