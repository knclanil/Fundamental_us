"""Non-destructive current analytics. Historical signals use aligned sessions only.
Holdings analytics use latest snapshots, never imply historical point-in-time fundamentals.
"""
import json
from pathlib import Path


def definitions(store):
    r=store.ref
    p=r('ft_asset_daily_price'); h=r('ft_etf_holdings'); s=r('ft_etf_holdings_snapshot')
    yield 'market_rotation_daily', f'''WITH aligned AS (
 SELECT p.ticker,p.trading_date,p.adjusted_close,SAFE_DIVIDE(p.adjusted_close,b.adjusted_close) relative
 FROM {p} p JOIN {p} b USING(trading_date) WHERE b.ticker='SPY' AND p.ticker IN (SELECT ticker FROM {r('dm_market_asset')} WHERE NOT STARTS_WITH(category,'global_')) AND p.adjusted_close>0 AND b.adjusted_close>0),
 lagged AS (SELECT *, LAG(adjusted_close) OVER w prev, LAG(relative,21) OVER w rel21,
 LAG(relative,63) OVER w rel63, LAG(relative,126) OVER w rel126,
 LAG(relative,252) OVER w rel252, LAG(adjusted_close,21) OVER w p21,
 LAG(adjusted_close,63) OVER w p63,LAG(adjusted_close,126) OVER w p126,LAG(adjusted_close,252) OVER w p252,
 AVG(adjusted_close) OVER (PARTITION BY ticker ORDER BY trading_date ROWS BETWEEN 199 PRECEDING AND CURRENT ROW) ma200,
 COUNT(*) OVER (PARTITION BY ticker ORDER BY trading_date ROWS BETWEEN 199 PRECEDING AND CURRENT ROW) n200
 FROM aligned WINDOW w AS (PARTITION BY ticker ORDER BY trading_date)),
 strength AS (SELECT *,100*SAFE_DIVIDE(relative,rel63) rs, SAFE_DIVIDE(adjusted_close,prev)-1 daily_return FROM lagged),
 momentum AS (SELECT *,100*SAFE_DIVIDE(rs,LAG(rs,21) OVER(PARTITION BY ticker ORDER BY trading_date)) rm FROM strength)
 SELECT *, SAFE_DIVIDE(adjusted_close,p21)-1 return_1m,SAFE_DIVIDE(adjusted_close,p63)-1 return_3m,
 SAFE_DIVIDE(adjusted_close,p126)-1 return_6m,SAFE_DIVIDE(adjusted_close,p252)-1 return_1y,
 SAFE_DIVIDE(relative,rel21)-1 relative_1m,SAFE_DIVIDE(relative,rel126)-1 relative_6m,SAFE_DIVIDE(relative,rel252)-1 relative_1y,
 CASE WHEN rs IS NULL OR rm IS NULL THEN 'INSUFFICIENT_HISTORY' WHEN rs>=100 AND rm>=100 THEN 'LEADING' WHEN rs>=100 THEN 'WEAKENING' WHEN rm>=100 THEN 'IMPROVING' ELSE 'LAGGING' END quadrant FROM momentum'''
    yield 'market_rotation_current', f'''SELECT a.category,d.*, RANK() OVER(PARTITION BY a.category,d.trading_date ORDER BY rs DESC) rank_in_category FROM {r('market_rotation_daily')} d JOIN {r('dm_market_asset')} a USING(ticker) WHERE NOT STARTS_WITH(a.category,'global_') QUALIFY d.trading_date=MAX(d.trading_date) OVER()'''
    yield 'market_holdings_current', f'''SELECT h.* FROM {h} h JOIN (SELECT portfolio_id,as_of,checksum FROM {s} QUALIFY ROW_NUMBER() OVER(PARTITION BY portfolio_id ORDER BY as_of DESC,retrieved_at DESC,checksum DESC)=1) s USING(portfolio_id,as_of,checksum) WHERE h.portfolio_id IN (SELECT portfolio_id FROM {r('dm_etf')} WHERE NOT STARTS_WITH(category,'global_'))'''
    yield 'market_holdings_changes', f'''WITH snapshots AS (SELECT portfolio_id,as_of,checksum FROM {s} QUALIFY ROW_NUMBER() OVER(PARTITION BY portfolio_id,as_of ORDER BY retrieved_at DESC,checksum DESC)=1), pairs AS (SELECT *,LAG(as_of) OVER w prior_date,LAG(checksum) OVER w prior_checksum FROM snapshots WINDOW w AS(PARTITION BY portfolio_id ORDER BY as_of)), weights AS (SELECT portfolio_id,as_of,checksum,ticker,SUM(weight_pct) weight FROM {h} WHERE portfolio_id IN (SELECT portfolio_id FROM {r('dm_etf')} WHERE NOT STARTS_WITH(category,'global_')) AND UPPER(asset_class)='EQUITY' AND ticker IS NOT NULL AND ticker!='' GROUP BY 1,2,3,4), changes AS (SELECT p.portfolio_id,p.as_of,p.prior_date,w.ticker,IF(w.as_of=p.as_of,w.weight,NULL) current_weight,IF(w.as_of=p.prior_date,w.weight,NULL) prior_weight FROM pairs p JOIN weights w ON p.portfolio_id=w.portfolio_id AND ((p.as_of=w.as_of AND p.checksum=w.checksum) OR (p.prior_date=w.as_of AND p.prior_checksum=w.checksum)) WHERE p.prior_date IS NOT NULL) SELECT portfolio_id,as_of,prior_date,ticker,MAX(current_weight) current_weight,MAX(prior_weight) prior_weight FROM changes GROUP BY 1,2,3,4'''
    yield 'market_rotation_weekly', f"SELECT * FROM {r('market_rotation_daily')} QUALIFY ROW_NUMBER() OVER(PARTITION BY ticker,DATE_TRUNC(trading_date,WEEK(MONDAY)) ORDER BY trading_date DESC)=1"
    yield 'market_holdings_overlap', f"WITH w AS (SELECT portfolio_id,as_of,ticker,SUM(weight_pct) weight FROM {r('market_holdings_current')} WHERE UPPER(asset_class)='EQUITY' AND weight_pct>0 GROUP BY 1,2,3) SELECT a.portfolio_id portfolio_a,b.portfolio_id portfolio_b,a.as_of date_a,b.as_of date_b,COUNT(*) shared_tickers,SUM(LEAST(a.weight,b.weight)) overlap_weight_pct FROM w a JOIN w b USING(ticker) WHERE a.portfolio_id<b.portfolio_id GROUP BY 1,2,3,4"
    yield 'market_holdings_matched', f'''WITH identities AS (SELECT REPLACE(UPPER(i.ticker),'.','-') ticker,ANY_VALUE(i.company_id) company_id FROM {r('dm_instrument')} i GROUP BY 1 HAVING COUNT(DISTINCT i.company_id)=1) SELECT h.*,i.company_id FROM {r('market_holdings_current')} h LEFT JOIN identities i ON REPLACE(UPPER(h.ticker),'.','-')=i.ticker AND UPPER(h.asset_class)='EQUITY' AND h.location='United States' '''
    yield 'market_weighted_fundamentals', f'''WITH facts AS (SELECT p.company_id,p.period_end,m.name metric,m.unit,f.value FROM {r('ft_period_fact')} l JOIN {r('dm_period')} p USING(period_id) JOIN {r('dm_metric')} m USING(metric_id) JOIN {r('ft_financials')} f ON l.fact_id=f.fact_id WHERE p.period_type='annual' AND m.unit='USD'), latest AS (SELECT * FROM facts QUALIFY period_end=MAX(period_end) OVER(PARTITION BY company_id)), ratios AS (SELECT company_id,MAX(period_end) period_end,SAFE_DIVIDE(MAX(IF(metric='net_income',value,NULL)),MAX(IF(metric='revenue',value,NULL))) net_margin,SAFE_DIVIDE(MAX(IF(metric='liabilities',value,NULL)),MAX(IF(metric='assets',value,NULL))) liabilities_assets FROM latest GROUP BY 1), long_values AS (SELECT company_id,period_end,metric,value FROM ratios UNPIVOT(value FOR metric IN(net_margin,liabilities_assets))) SELECT h.portfolio_id,h.as_of,l.metric,SUM(h.weight_pct*l.value)/NULLIF(SUM(h.weight_pct),0) weighted_value,SUM(h.weight_pct) covered_weight_pct,COUNT(DISTINCT h.company_id) covered_companies FROM {r('market_holdings_matched')} h JOIN long_values l USING(company_id) WHERE h.weight_pct>0 AND DATE_DIFF(CURRENT_DATE(),l.period_end,DAY) BETWEEN 0 AND 550 GROUP BY 1,2,3'''
    yield 'market_breadth', f'''WITH prices AS (SELECT instrument_id,trading_date,adjusted_close,AVG(adjusted_close) OVER w ma200,COUNT(*) OVER w n FROM {r('ft_daily_price')} WINDOW w AS(PARTITION BY instrument_id ORDER BY trading_date ROWS BETWEEN 199 PRECEDING AND CURRENT ROW)), latest AS (SELECT * FROM prices QUALIFY ROW_NUMBER() OVER(PARTITION BY instrument_id ORDER BY trading_date DESC)=1), company AS (SELECT i.company_id,p.* FROM latest p JOIN {r('dm_instrument')} i USING(instrument_id) QUALIFY COUNT(*) OVER(PARTITION BY i.company_id)=1) SELECT h.portfolio_id,h.as_of,COUNT(DISTINCT h.company_id) matched_companies,COUNT(DISTINCT IF(p.n=200 AND DATE_DIFF(CURRENT_DATE(),p.trading_date,DAY) BETWEEN 0 AND 7,h.company_id,NULL)) eligible_companies,SAFE_DIVIDE(SUM(IF(p.n=200 AND DATE_DIFF(CURRENT_DATE(),p.trading_date,DAY) BETWEEN 0 AND 7 AND p.adjusted_close>p.ma200,h.weight_pct,0)),SUM(IF(p.n=200 AND DATE_DIFF(CURRENT_DATE(),p.trading_date,DAY) BETWEEN 0 AND 7,h.weight_pct,0))) weight_fraction_above_200d FROM {r('market_holdings_matched')} h LEFT JOIN company p USING(company_id) WHERE h.weight_pct>0 GROUP BY 1,2'''


def run_analytics(store):
    from .expansion import QueryBudgetReached
    from .market_v60 import SCHEMA
    from .run import TABLES
    report={'status':'RUNNING','views':[],'audit':{}}
    from .maintenance_v71 import audit_checkpoint, audit_order, checked_now
    TABLES.update(SCHEMA)
    try:
        for name,sql in definitions(store):
            report['active_view']=name
            print(f'Creating analytics view: {name}',flush=True)
            store.q(f'CREATE OR REPLACE VIEW {store.ref(name)} AS {sql}')
            report['views'].append(name)
        report.pop('active_view',None)
        report['price_coverage']=[dict(ticker=x[0],rows=x[1],first=str(x[2]),last=str(x[3]),invalid=x[4]) for x in store.q(f"SELECT ticker,COUNT(*),MIN(trading_date),MAX(trading_date),COUNTIF(adjusted_close IS NULL OR adjusted_close<=0 OR low>LEAST(open,close) OR high<GREATEST(open,close) OR volume<0) FROM {store.ref('ft_asset_daily_price')} GROUP BY ticker")[0]]
        # Audit each key independently; no expensive provenance scan by default.
        report['rotation_sample']=[dict(x.items()) for x in store.q(f"SELECT ticker,category,trading_date,rs,rm,quadrant,rank_in_category FROM {store.ref('market_rotation_current')} ORDER BY category,ticker")[0]]
        previous, save = audit_checkpoint(store)
        report['prior_audit'] = previous.copy()
        for name in audit_order(TABLES, previous):
            keys = TABLES[name][0]
            try:
                rows=store.q(f'SELECT COUNT(*),COUNT(*)-COUNT(DISTINCT TO_JSON_STRING(STRUCT({keys}))) FROM {store.ref(name)}')[0]
            except QueryBudgetReached as exc:
                report.setdefault('deferred_tables', {})[name]=str(exc)
                if store.bytes>=getattr(store,'run_budget',4*1024**3)-10*1024**2: break
                continue
            report['audit'][name]=checked_now(rows[0][0],rows[0][1])
            previous[name]=report['audit'][name]
            save(previous)
        report['status']='ISSUES_FOUND' if any(x['duplicate_keys'] for x in report['audit'].values()) else ('RESUME_REQUIRED' if len(report['audit'])!=len(TABLES) else 'KEY_AUDIT_COMPLETE')
    except QueryBudgetReached as exc:report.update(status='RESUME_REQUIRED',error=str(exc))
    except Exception as exc:report.update(status='FAILED',error=str(exc));raise
    finally:
        for n in SCHEMA:TABLES.pop(n,None)
        report['query_bytes_billed']=store.bytes
        Path('pilot-evidence').mkdir(exist_ok=True)
        Path('pilot-evidence/analytics_v70.json').write_text(json.dumps(report,indent=2,default=str))

if __name__=='__main__':
    from .expansion import ExpansionStore
    run_analytics(ExpansionStore())
