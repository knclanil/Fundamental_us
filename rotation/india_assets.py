"""India asset inventory: linked index prices and native asset prices, no FX guesses."""
import pandas as pd
from .engine import HORIZONS


def load(store):
    d=store.dataset
    rows=store.q(f'''WITH prices AS (
      SELECT a.code,p.trading_date,p.close,p.adjusted_close,p.source,p.retrieved
      FROM `{d}.ind_current_dm_asset` a JOIN `{d}.ind_current_ft_asset_daily_price` p ON p.entity_id=a.code
      UNION ALL
      SELECT a.code,p.trading_date,p.close,p.adjusted_close,p.source,p.retrieved
      FROM `{d}.ind_current_dm_asset` a JOIN `{d}.ind_current_ft_index_daily_price` p ON p.entity_id=a.index_id
    ) SELECT a.code,a.name,a.asset_class,a.currency,a.price_type,i.category,
      CAST(p.trading_date AS DATE),p.close,p.adjusted_close,p.source
    FROM `{d}.ind_current_dm_asset` a LEFT JOIN `{d}.ind_current_dm_index` i ON i.id=a.index_id
    LEFT JOIN prices p ON p.code=a.code AND p.close>0
    QUALIFY ROW_NUMBER() OVER(PARTITION BY a.code,p.trading_date ORDER BY IF(STARTS_WITH(UPPER(p.source),'NSE'),0,1),p.retrieved DESC,p.source,p.close DESC)=1''')[0]
    return pd.DataFrame([tuple(r) for r in rows],columns=['ticker','label','asset_class','currency','price_type','index_category','date','price','adjusted','source'])


def candidates(assets, indices):
    # Broad index fallback, even if asset registry has not yet been populated.
    fallback=indices[indices.category.str.upper().isin(['BENCHMARK','REAL_ASSET'])].copy()
    fallback=fallback[~fallback.ticker.isin(assets.ticker)]
    fallback['asset_class']=fallback.category.map(lambda c:'REAL_ASSET' if c.upper()=='REAL_ASSET' else 'EQUITY')
    fallback['currency']='INR';fallback['price_type']='PRICE_INDEX';fallback['index_category']=fallback.category
    fallback['adjusted']=None;fallback['source']='INDEX'
    return pd.concat([assets,fallback[assets.columns]],ignore_index=True)


def eligibility(row):
    from .dashboard_model import INDIA_ASSETS
    if row.ticker=='NIFTY_500':return 'BENCHMARK_ONLY',None
    if str(row.index_category).upper() in ('SECTOR','FACTOR','THEMATIC','STRATEGY'):return 'OTHER_ROTATION_CATEGORY',None
    if row.currency!='INR':return 'NON_INR',None
    if row.asset_class=='CURRENCY':return 'FX_NOT_ASSET',None
    if row.ticker not in INDIA_ASSETS:return 'NOT_IN_DASHBOARD_REGISTRY',None
    basis={'PRICE_INDEX':'INR price index','TOTAL_RETURN_INDEX':'INR total return index','SPOT':'INR spot price','FUTURES_QUOTE':'INR futures quote','ETF':'INR adjusted ETF price','ETF_PRICE':'INR adjusted ETF price'}.get(row.price_type)
    return ('ELIGIBLE',basis) if basis else ('UNSUPPORTED_RETURN_BASIS',None)


def horizon_status(n):
    return {h:('AVAILABLE' if n>=a+b+1 else 'INSUFFICIENT_HISTORY') for h,(a,b) in HORIZONS.items()}
