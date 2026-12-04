"""Reported portfolio membership and classification, without guessing foreign tickers."""
import hashlib
import pandas as pd
from frontend.star import clean, norm, fund_ticker
from global_core.market_registry import INVENTORY

US_SECTORS=dict(zip(['Technology','Financials','Health Care','Energy','Consumer Staples','Consumer Discretionary','Industrials','Materials','Utilities','Communication Services','Real Estate'], 'XLK XLF XLV XLE XLP XLY XLI XLB XLU XLC XLRE'.split()))
US_FACTORS={'IVE':['s&p 500 value'],'IVW':['s&p 500 growth'],'MTUM':['usa momentum factor'],'QUAL':['usa quality factor'],'USMV':['msci usa min vol','msci usa minimum volatility'],'IWM':['russell 2000'],'VYM':['high dividend yield']}

def memberships(rows,scope):
    result=[]
    sectors=US_SECTORS if scope=='USA' else {v:k for k,v in INVENTORY['sector'].items() if k!='REET'}
    sector_map={norm(k):v for k,v in sectors.items()}
    countries={norm(v):k for k,v in INVENTORY['country'].items()}
    for r in rows.to_dict('records'):
        country,exchange,ticker,name=(clean(r.get(k)) for k in ('location','exchange','ticker','name'))
        if clean(r.get('asset_class')).upper()!='EQUITY' or not all((country,exchange,ticker,name)):continue
        if scope=='USA' and country!='United States':continue
        category=clean(r.get('category')).lower(); pid=clean(r.get('portfolio_id')); fund=clean(r.get('fund_name'))
        if scope=='USA' and category.startswith('global_'):continue
        if scope=='Global' and not category.startswith('global_'):continue
        identity=hashlib.sha256('|'.join([country,exchange,ticker]).encode()).hexdigest()[:24]
        # US warehouse tickers are usable only for US exchange-listed securities.
        symbol=ticker if country=='United States' and any(x in exchange.upper() for x in ('NASDAQ','NEW YORK STOCK EXCHANGE','NYSE')) else 'unmapped:'+identity
        def add(kind,code,label,relationship,proxy=None):
            result.append(dict(isin=identity,symbol=symbol,name=name,index_code=code,proxy=proxy or code,index_name=label,category=kind,as_of=r.get('as_of'),country=country,exchange=exchange,source_portfolio=pid,relationship=relationship))
        sector=clean(r.get('sector')); code=sector_map.get(norm(sector))
        if sector:add('SECTOR','classification:'+norm(sector),sector+' (classification)','Reported sector classification',code)
        if scope=='Global':add('COUNTRY',countries.get(norm(country),'country:'+norm(country)),country,'Reported country classification')
        if 'factor' in category or 'sector' in category:
            kind='FACTOR' if 'factor' in category else 'SECTOR'
            code=fund_ticker(r,INVENTORY['factor' if kind=='FACTOR' else 'sector']) if scope=='Global' else ''
            if scope=='USA' and kind=='FACTOR':
                hits=[t for t,a in US_FACTORS.items() if any(norm(x) in norm(fund) for x in a)];code=hits[0] if len(hits)==1 else ''
            # Unmatched portfolios retain their own identity; never assign proxy by order.
            if pid:add(kind,'portfolio:'+pid,fund or pid,'Reported ETF membership',code or None)
    return pd.DataFrame(result).drop_duplicates(['isin','index_code']) if result else pd.DataFrame()
