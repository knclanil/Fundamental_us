"""Trailing-only analytics and isolated supplemental acquisition. PCR intentionally absent."""
import json, math
from pathlib import Path
from datetime import datetime, timezone, timedelta
import numpy as np
import pandas as pd

ETF={'GOLDBEES.NS':'GOLD','GOLDADD.NS':'GOLD','SILVERBEES.NS':'SILVER','SBISILVER.NS':'SILVER','SILVERADD.NS':'SILVER','LIQUIDBEES.NS':'CASH','LTGILTBEES.NS':'GOVERNMENT_BOND','EBBETF0430.NS':'CORPORATE_BOND'}
VOL={'^INDIAVIX':'India','^VIX':'USA','^VIX9D':'USA','^VIX3M':'USA','^VIX6M':'USA','^VXN':'USA','^RVX':'USA','^VVIX':'USA'}
FLOW_URL='https://www.nseindia.com/api/fiidiiTradeReact'

def parse_flows(payload):
    out=[]
    for r in payload:
        cat=str(r['category']).upper(); cat='FII/FPI' if 'FII' in cat or 'FPI' in cat else 'DII' if 'DII' in cat else None
        if not cat:continue
        day=pd.to_datetime(r['date'],dayfirst=True).date().isoformat()
        buy,sell,net=[float(str(r[k]).replace(',','')) for k in ('buyValue','sellValue','netValue')]
        if not all(map(math.isfinite,[buy,sell,net])) or min(buy,sell)<0 or abs(buy-sell-net)>.05:raise ValueError('Invalid flow reconciliation')
        out.append(dict(trading_date=day,category=cat,buy=buy,sell=sell,net=net,source=FLOW_URL))
    if len(out)!=2 or len({r['category'] for r in out})!=2 or len({r['trading_date'] for r in out})!=1:raise ValueError('Incomplete flow pair')
    return out

def acquire(store):
    from bigquery_pilot.run import TABLES,Store
    from bigquery_pilot.market_v60 import SCHEMA
    from bigquery_pilot.model import price_rows
    import requests,yfinance as yf
    report={}; today=datetime.now(timezone.utc).date(); start=today-timedelta(days=1827)
    flow=('trading_date,category','trading_date:DATE,category:STRING,buy:FLOAT64,sell:FLOAT64,net:FLOAT64,source:STRING','trading_date',['category'])
    specs={'an_ft_institutional_flow_daily':flow,'ft_asset_daily_price':SCHEMA['ft_asset_daily_price']}
    TABLES.update(specs)
    try:
        store.storage_guard()
        n='an_ft_institutional_flow_daily'; t=store.bq.Table(store.dataset+'.'+n,schema=[store.bq.SchemaField(*s.split(':')) for s in flow[1].split(',')]);store.client.create_table(t,exists_ok=True)
        try:
            with requests.Session() as s:
                s.headers.update({'User-Agent':'Mozilla/5.0','Accept':'application/json,text/html,*/*'})
                s.get('https://www.nseindia.com/',timeout=20).raise_for_status();r=s.get(FLOW_URL,timeout=20);r.raise_for_status(); rows=parse_flows(r.json())
            Store.merge(store,n,rows);report['flows']='OK'
        except Exception as e:report['flows']=str(e)
        staged=[]
        for ticker in list(ETF)+[t for t in VOL if t!='^VIX']:
            try:
                f=yf.Ticker(ticker).history(start=start.isoformat(),end=today.isoformat(),auto_adjust=False,actions=False,raise_errors=True,timeout=20)
                rows,_=price_rows(f,start,today-timedelta(days=1),0)
                if not rows:raise ValueError('No prices')
                for row in rows:row.pop('instrument_id');row['ticker']=ticker
                staged.extend(rows);report[ticker]=len(rows)
            except Exception as e:report[ticker]=str(e)
        Store.merge(store,'ft_asset_daily_price',staged)
    finally:
        for n in specs:TABLES.pop(n,None)
        Path('pilot-evidence/v30_acquisition.json').write_text(json.dumps(report,indent=2))

def enrich(d):
    d=d.sort_values('date').copy(); groups=['scope','category','ticker']; g=d.groupby(groups)
    q=d.intermediate_quadrant; trend=d.trend; duration=d.intermediate_duration
    d['lifecycle']=np.select([q.eq('INSUFFICIENT_HISTORY'),q.eq('LAGGING')&trend.eq('BEARISH')&d.intermediate_rm.lt(98),q.eq('LAGGING')&trend.eq('BEARISH'),q.eq('LAGGING')|q.eq('NEUTRAL'),q.eq('IMPROVING')&trend.ne('BULLISH'),q.eq('IMPROVING'),q.eq('LEADING')&duration.ge(21),q.eq('LEADING'),q.eq('WEAKENING')],['Unavailable','Capitulation','Breakdown','Stabilization','Early Recovery','Emerging Leadership','Established Leadership','Confirmed Leadership','Deteriorating Leadership'],default='Unavailable')
    return d

def validation(d):
    d=d.sort_values('date').copy();g=d.groupby(['scope','category','ticker']); out=[]
    for h in (5,21,63,126):
        x=d[['scope','category','ticker','date','lifecycle','event']].copy();x['horizon']=h;x['forward_return']=g.price.shift(-h)/d.price-1;x['excess_return']=(g.price.shift(-h)/d.price)/(g.benchmark_price.shift(-h)/d.benchmark_price)-1
        x=x[x.event.fillna('').ne('')].dropna(subset=['forward_return','excess_return']);out.append(x)
    return pd.concat(out,ignore_index=True)

def supplemental(store,d,prices,assets):
    path=Path('pilot-evidence'); report={}
    # India holdings are extracted independently by full_sweep before optional analytics.
    from .knowledge import extract
    report.update(extract(store,path,usa_only=True))
    def save(name,frame):
        if not frame.empty:frame.to_csv(path/f'v30_{name}.csv.gz',index=False,compression='gzip')
    save('validation',validation(d))
    def series(frame,t):
        z=frame[frame.ticker.eq(t)].dropna(subset=['date','price']);return pd.Series(z.price.astype(float).values,index=pd.to_datetime(z.date)).sort_index().rename(t)
    ratios=[]
    for scope,frame,pairs in [('USA',prices,[('VTI','IEF'),('HYG','LQD'),('HYG','IEF'),('IWM','SPY'),('GLD','VTI'),('DBC','IEF'),('TLT','SHY'),('SLV','GLD'),('IVW','IVE'),('VTI','BIL'),('^VIX','^VIX3M')]),('Global',prices,[('ACWI','BIL'),('ACWI','GLD'),('ACWI','BNDX')]),('India',assets,[('NIFTY_500','GOLDBEES.NS'),('NIFTY_500','OVERNIGHT_INDEX'),('NIFTY_500','GSEC_10Y'),('SILVERBEES.NS','GOLDBEES.NS'),('GSEC_LONG','GSEC_SHORT')])]:
        for a,b in pairs:
            z=pd.concat([series(frame,a),series(frame,b)],axis=1,join='inner').dropna();z=z[(z>0).all(axis=1)]
            if z.empty:continue
            v=z[a]/z[b];ratios.append(pd.DataFrame({'date':v.index,'scope':scope,'pair':a+'/'+b,'ratio':v.values,'change_21':v.pct_change(21).values,'change_63':v.pct_change(63).values}))
    if ratios:save('intermarket',pd.concat(ratios))
    vols=[]
    for t,scope in VOL.items():
        v=series(prices,t);z=pd.DataFrame({'date':v.index,'scope':scope,'ticker':t,'level':v.values,'ma21':v.rolling(21).mean().values,'percentile252':v.rolling(252,min_periods=126).rank(pct=True).values});vols.append(z)
    save('volatility',pd.concat(vols))
    # Regime uses trailing observed cross-sectional breadth, not economic forecasts.
    a=d[d.category.eq('asset')].copy();a['positive']=a.return_3m.gt(0).where(a.return_3m.notna());a['leading']=a.intermediate_quadrant.eq('LEADING').where(a.intermediate_rs.notna());a['above']=a.price.gt(a.ma200).where(a.ma200.notna())
    z=a.groupby(['scope','date']).agg(positive=('positive','mean'),leading=('leading','mean'),above200=('above','mean'),eligible=('above','count')).reset_index();z['regime']=np.select([z.eligible.lt(3),z.positive.lt(.25)&z.above200.lt(.3),z.positive.gt(.7)&z.above200.gt(.7),z.positive.gt(.5)&z.above200.lt(.5),z.positive.lt(.5)&z.above200.gt(.5)],['Mixed / Transitional','Risk-off','Expansion','Recovery','Slowdown'],default='Mixed / Transitional');save('regime',z)
    queries={'flows':f'SELECT * FROM {store.ref("an_ft_institutional_flow_daily")} ORDER BY trading_date', 'holdings':f'SELECT * FROM {store.ref("global_holdings_mapped")}',  'star_holdings':f"SELECT h.*,e.category,e.fund_name FROM {store.ref('ft_etf_holdings')} h JOIN (SELECT portfolio_id,as_of,checksum FROM {store.ref('ft_etf_holdings_snapshot')} QUALIFY ROW_NUMBER() OVER(PARTITION BY portfolio_id ORDER BY as_of DESC,retrieved_at DESC,checksum DESC)=1) s USING(portfolio_id,as_of,checksum) JOIN {store.ref('dm_etf')} e USING(portfolio_id)", 'weighted':f'SELECT * FROM {store.ref("market_weighted_fundamentals")}', 'breadth':f'SELECT * FROM {store.ref("market_breadth")}' }
    for name,sql in queries.items():
        try:
            rows=store.q(sql)[0];f=pd.DataFrame([dict(r.items()) for r in rows]);
            if name=='flows' and not f.empty:
                f=f.sort_values('trading_date');g=f.groupby('category').net
                for n in (5,21,63,126,252):f[f'net_{n}']=g.transform(lambda s:s.rolling(n).sum())
            save(name,f);report[name]=len(f)
        except Exception as e:report[name]=str(e)
    (path/'v30_coverage.json').write_text(json.dumps(report,indent=2))
