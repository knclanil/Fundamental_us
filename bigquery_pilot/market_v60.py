"""US market acquisition. Independent price proxies and source-ID holdings.
No inferred join between a price proxy and an unverified BlackRock portfolio.
"""
import os, csv, io, hashlib, json, math, time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import requests
from fundamentals.blackrock_holdings import BASE, HEADERS
from .run import TABLES, Store
from .model import price_rows

from rotation.asset_registry import US_ASSETS
ASSETS = list(US_ASSETS)+["^VIX"]
SECTORS = 'XLC XLY XLP XLE XLF XLV XLI XLB XLRE XLK XLU'.split()
FACTORS = 'IVE IVW MTUM QUAL USMV IWM VYM'.split()
PORTFOLIOS = {**{p:'factor' for p in '239695 239728 256101 239563 239725 239710 251614'.split()}, **{p:'sector' for p in '239505 239511 239506 239524 239508 239507 239520 239503 239523 239514 239522'.split()}, '239707':'broad','239714':'broad'}
SCHEMA = {
 'dm_market_asset': ('ticker,category','ticker:STRING,category:STRING,benchmark:STRING',None,['ticker']),
 'ft_asset_daily_price': ('ticker,trading_date','ticker:STRING,trading_date:DATE,open:FLOAT64,high:FLOAT64,low:FLOAT64,close:FLOAT64,adjusted_close:FLOAT64,volume:INT64','trading_date',['ticker']),
 'dm_etf': ('portfolio_id','portfolio_id:STRING,category:STRING,fund_name:STRING',None,None),
 'ft_etf_holdings_snapshot': ('portfolio_id,as_of,checksum','portfolio_id:STRING,as_of:DATE,checksum:STRING,requested_date:DATE,retrieved_at:TIMESTAMP,source_url:STRING,http_status:INT64,row_count:INT64,raw_csv:STRING','as_of',['portfolio_id']),
 'ft_etf_holdings': ('portfolio_id,as_of,checksum,row_number','portfolio_id:STRING,as_of:DATE,checksum:STRING,row_number:INT64,ticker:STRING,name:STRING,asset_class:STRING,sector:STRING,exchange:STRING,location:STRING,weight_pct:FLOAT64','as_of',['portfolio_id']),
 'etl_market_state': ('kind,item','kind:STRING,item:STRING,last_success:DATE,status:STRING,error:STRING',None,None),
}

def parse_snapshot(raw, requested):
    rows=list(csv.reader(io.StringIO(raw.decode('utf-8-sig'))))
    i=next((i for i,r in enumerate(rows) if r[:2]==['Ticker','Name'] and 'Asset Class' in r),None)
    if i is None: raise ValueError('Missing holdings header')
    actual=next((r[1] for r in rows[:i] if len(r)>1 and r[0].strip()=='Fund Holdings as of'),None)
    if not actual or datetime.strptime(actual.strip(),'%b %d, %Y').date()!=requested: raise ValueError('Holdings date mismatch')
    weight=next((k for k in ('Weight (%)','Market Weight') if k in rows[i]),None)
    if not weight: raise ValueError('Missing portfolio weights')
    out=[]
    for j,r in enumerate(rows[i+1:],i+2):
        if len(r)!=len(rows[i]): continue
        d=dict(zip(rows[i],r))
        if not d['Name'].strip() or not d['Asset Class'].strip(): continue
        w=None if d[weight].strip() in ('','-') else float(d[weight].replace(',','').replace('%',''))
        if w is not None and not math.isfinite(w): raise ValueError('Invalid weight')
        out.append(dict(row_number=j,ticker=d['Ticker'].strip(),name=d['Name'],asset_class=d['Asset Class'],sector=d.get('Sector'),exchange=d.get('Exchange'),location=d.get('Location'),weight_pct=w))
    if sum(r['asset_class'].upper()=='EQUITY' for r in out)<10 or not 90<=sum(r['weight_pct'] for r in out if r['weight_pct'] is not None)<=110: raise ValueError('Incomplete holdings or invalid total weight')
    return rows[0][0],out

def fetch_snapshot(pid,today,session):
    errors=[]
    for offset in range(1,15):
        day=today-timedelta(days=offset)
        if day.weekday()>4:continue
        try:
            r=session.get(BASE,params=dict(appType='PRODUCT_PAGE',appSubType='ISHARES',targetSite='us-ishares',locale='en_US',portfolioId=pid,userType='individual',asOfDate=day.strftime('%Y%m%d'),component='holdings'),headers=HEADERS,timeout=25)
            r.raise_for_status(); name,rows=parse_snapshot(r.content,day)
            key=dict(portfolio_id=pid,as_of=day.isoformat(),checksum=hashlib.sha256(r.content).hexdigest())
            meta=dict(**key,requested_date=day.isoformat(),retrieved_at=datetime.now(timezone.utc).isoformat(),source_url=r.url,http_status=r.status_code,row_count=len(rows),raw_csv=r.content.decode('utf-8-sig'))
            return name,meta,[dict(**key,**row) for row in rows]
        except (ValueError,requests.RequestException,UnicodeError) as e: errors.append(f'{day}: {e}')
    raise ValueError('; '.join(errors)[-1500:])

def run_market(store,minutes=45,global_scope=False,prices_only=False,holdings_only=False):
    import yfinance as yf
    from .expansion import QueryBudgetReached
    report={'status':'RUNNING','prices':{},'holdings':{}}
    path=Path('pilot-evidence/global_market_v11.json' if global_scope else 'pilot-evidence/market_v60.json');path.parent.mkdir(exist_ok=True)
    deadline=time.monotonic()+minutes*60; today=datetime.now(timezone.utc).date(); ds=today.isoformat()
    if global_scope:
        from global_core.market_registry import GLOBAL_SYMBOLS, GLOBAL_PORTFOLIOS, exposures, provider_symbol, DISABLED_SYMBOLS
        symbols=GLOBAL_SYMBOLS
        report["disabled_symbols"]=sorted(DISABLED_SYMBOLS)
        report["provider_symbols"]={t:provider_symbol(t) for t in symbols}
        portfolios=GLOBAL_PORTFOLIOS
        categories=[dict(ticker=r['ticker'],category='global_'+r['category'],benchmark='ACWI') for r in exposures()]
    else:
        from rotation.v30 import ETF
        symbols=list(dict.fromkeys(ASSETS+SECTORS+FACTORS+list(ETF)))
        portfolios=PORTFOLIOS
        categories=[dict(ticker=t,category=c,benchmark='VTI') for c,ts in [('asset',ASSETS),('sector_proxy',SECTORS),('factor_proxy',FACTORS)] for t in ts]
    if prices_only:portfolios={}
    if holdings_only:symbols=[]
    # Store.merge uses the existing shared query budget and staging cleanup.
    TABLES.update(SCHEMA)
    try:
        store.storage_guard()
        for n,(_,spec,part,cluster) in SCHEMA.items():
            t=store.bq.Table(store.dataset+'.'+n,schema=[store.bq.SchemaField(*x.split(':')) for x in spec.split(',')])
            if part:t.time_partitioning=store.bq.TimePartitioning(type_='MONTH',field=part)
            if cluster:t.clustering_fields=cluster
            store.client.create_table(t,exists_ok=True)
        state=store.ref('etl_market_state')
        done={(r[0],r[1]) for r in store.q(f"SELECT kind,item FROM {state} WHERE last_success=DATE '{ds}' AND status='OK'")[0]}
        Store.merge(store,'dm_market_asset',categories)
        staged={n:[] for n in SCHEMA}
        def checkpoint(kind,item,error=None):
            staged['etl_market_state'].append(dict(kind=kind,item=item,last_success=ds if error is None else None,status='OK' if error is None else 'ERROR',error=error))
        latest={r[0]:r[1] for r in store.q(f'SELECT ticker,MAX(trading_date) FROM {store.ref("ft_asset_daily_price")} GROUP BY ticker')[0]} if symbols else {}
        # Missing series first; weekly full-window reconciliation repairs older gaps.
        symbols=sorted(symbols,key=lambda t: t in latest)
        for ticker in symbols:
            if time.monotonic()>=deadline:break
            if not os.getenv('ASSET_FULL_BACKFILL') and ('price',ticker) in done and latest.get(ticker) and (today-latest[ticker]).days<=7:report['prices'][ticker]='CURRENT';continue
            store.storage_guard()
            try:
                start=today-timedelta(days=1827); end=today-timedelta(days=1)
                if ticker in latest and latest[ticker] and today.weekday()!=5 and not os.getenv('ASSET_FULL_BACKFILL'):start=max(start,latest[ticker]-timedelta(days=14))
                frame=yf.Ticker(provider_symbol(ticker) if global_scope else ticker).history(start=start.isoformat(),end=today.isoformat(),auto_adjust=False,actions=False,raise_errors=True,timeout=30)
                if frame.index.has_duplicates:raise ValueError('Duplicate sessions')
                rows,_=price_rows(frame,start,end,0)
                if len(rows)<1 or (end-date.fromisoformat(rows[-1]['trading_date'])).days>7:raise ValueError('Insufficient or stale five-year history')
                for r in rows:r.pop('instrument_id');r['ticker']=ticker
            except Exception as e:
                report['prices'][ticker]=str(e);checkpoint('price',ticker,str(e)[:1000]);continue
            staged['ft_asset_daily_price'].extend(rows);checkpoint('price',ticker);report['prices'][ticker]=len(rows)
        existing={(r[0],str(r[1]),r[2]) for r in store.q(f'SELECT portfolio_id,as_of,checksum FROM {store.ref("ft_etf_holdings_snapshot")}')[0]} if portfolios else set()
        with requests.Session() as session:
            for pid,category in portfolios.items():
                if time.monotonic()>=deadline:break
                if ('holdings',pid) in done:report['holdings'][pid]='CURRENT';continue
                store.storage_guard()
                try:name,meta,rows=fetch_snapshot(pid,today,session)
                except (ValueError,requests.RequestException) as e:
                    report['holdings'][pid]=str(e);checkpoint('holdings',pid,str(e)[:1000]);continue
                staged['dm_etf'].append(dict(portfolio_id=pid,category=category,fund_name=name))
                if (pid,meta['as_of'],meta['checksum']) in existing:
                    checkpoint('holdings',pid);report['holdings'][pid]='UNCHANGED';continue
                staged['ft_etf_holdings'].extend(rows)
                staged['ft_etf_holdings_snapshot'].append(meta);checkpoint('holdings',pid);report['holdings'][pid]=len(rows)
        for n in ('ft_asset_daily_price','dm_etf','ft_etf_holdings','ft_etf_holdings_snapshot','etl_market_state'):
            store.storage_guard()
            Store.merge(store,n,staged[n])
        report['status']='SWEEP_FINISHED' if len(report['prices'])==len(symbols) and len(report['holdings'])==len(portfolios) else 'RESUME_REQUIRED'
    except QueryBudgetReached as e:report.update(status='RESUME_REQUIRED',stop_reason=str(e))
    except Exception as e:report.update(status='FAILED',error=str(e));raise
    finally:
        for n in SCHEMA:TABLES.pop(n,None)
        report['query_bytes_billed']=store.bytes;path.write_text(json.dumps(report,indent=2))
