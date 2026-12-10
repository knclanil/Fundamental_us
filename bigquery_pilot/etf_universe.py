"""ETF membership, not market capitalization ranking. Preserve prior acquisition state."""
from datetime import timedelta, datetime, timezone
from pathlib import Path
import uuid
from fundamentals.blackrock_holdings import FUNDS, parse_holdings, combine, fetch


def load_holdings(today, root=None):
    root = Path(root or Path(__file__).resolve().parents[1]/'data')
    local = {f:parse_holdings((root/f'{f}_holdings.csv').read_bytes(),f) for f in FUNDS}
    dates = {r['holdings_as_of'] for rows in local.values() for r in rows.values()}
    if len(dates)!=1: raise ValueError('Bundled holdings dates differ')
    day=today-timedelta(days=1)
    while day.weekday()>=5: day-=timedelta(days=1)
    if str(day)<=next(iter(dates)): return combine(local),'BUNDLED',None
    try:
        fresh={f:fetch(f,day.strftime('%Y%m%d')) for f in FUNDS}
        return combine(fresh),'BLACKROCK',None
    except Exception as exc:
        return combine(local),'BUNDLED_FALLBACK',f'{type(exc).__name__}: {exc}'


def select_members(holdings, listed):
    aliases={}
    for ticker,cik in listed.items(): aliases.setdefault(ticker.replace('.','-'),[]).append((ticker,cik))
    groups={}; unmatched=[]
    for row in holdings:
        if row['location']!='United States': continue
        matches=aliases.get(row['ticker'],[])
        if len(matches)!=1:
            unmatched.append(row['ticker']); continue
        ticker,cik=matches[0]
        groups.setdefault(cik,[]).append({**row,'ticker':ticker,'cik':cik})
    members=[]
    for cik,rows in sorted(groups.items()):
        primary=min(rows,key=lambda r:(-int(r['in_IWV']),-int(r['etf_count']),r['ticker']))
        members.append(dict(ticker=primary['ticker'],cik=cik,holdings_as_of=primary['holdings_as_of'],
                            in_IWV=any(r['in_IWV'] for r in rows),in_IWB=any(r['in_IWB'] for r in rows),
                            in_IWM=any(r['in_IWM'] for r in rows),share_classes=sorted(r['ticker'] for r in rows)))
    if not members: raise ValueError('No SEC-matched ETF companies')
    return members,sorted(unmatched)


def publish_members(store,members,report):
    state=store.ref('etl_v521_universe'); target=store.ref('etl_v523_membership')
    schema=[store.bq.SchemaField(k,t,mode=m) for k,t,m in [('ticker','STRING','REQUIRED'),('cik','INT64','REQUIRED'),('holdings_as_of','STRING','REQUIRED'),('in_IWV','BOOL','NULLABLE'),('in_IWB','BOOL','NULLABLE'),('in_IWM','BOOL','NULLABLE'),('share_classes','STRING','REPEATED')]]
    table=store.bq.Table(store.dataset+'.etl_v523_membership',schema=schema)
    store.client.create_table(table,exists_ok=True)
    previous=store.q(f'SELECT MAX(holdings_as_of) FROM {target}')[0][0][0]
    current=members[0]['holdings_as_of']
    if previous is None or current>=previous:
        # Keep already acquired primary ticker when still a member, avoiding instrument relabeling.
        acquired={r.cik:r.ticker for r in store.q(f"SELECT cik,ticker FROM {state} WHERE status='ACQUIRED' ORDER BY ticker DESC")[0]}
        for r in members:
            if acquired.get(r['cik']) in r['share_classes']: r['ticker']=acquired[r['cik']]
        store.client.load_table_from_json(members,table.reference,job_config=store.bq.LoadJobConfig(schema=schema,write_disposition='WRITE_TRUNCATE')).result()
    else: report['universe_source']='PERSISTED_NEWER_SNAPSHOT'
    report['holdings_as_of']=max(current,previous or current)
    store.q(f'''MERGE {state} T USING {target} S ON T.ticker=S.ticker
    WHEN MATCHED AND T.cik=S.cik AND T.status IN ('PENDING_RANK','RANK_ERROR','EXCLUDED','RANKED') THEN UPDATE SET status='ETF_READY',attempts=0,error=NULL
    WHEN NOT MATCHED THEN INSERT(ticker,cik,status,attempts) VALUES(S.ticker,S.cik,'ETF_READY',0)''')
    # A reused ticker must never inherit another issuer's acquisition checkpoint.
    conflicts=store.q(f'''SELECT DISTINCT M.ticker, M.cik AS membership_cik, S.cik AS checkpoint_cik
        FROM {target} M JOIN {state} S USING(ticker)
        WHERE M.cik IS DISTINCT FROM S.cik ORDER BY M.ticker''')[0]
    report['identity_conflicts']=[dict(ticker=r.ticker,membership_cik=r.membership_cik,
                                       checkpoint_cik=r.checkpoint_cik) for r in conflicts]
    report['identity_conflict_count']=len(report['identity_conflicts'])
    report['identity_conflict_policy']='QUARANTINE_TICKER_PRESERVE_CHECKPOINT'
    return store.q(f'SELECT S.ticker,S.cik,S.status,S.attempts FROM {state} S JOIN {target} M USING(ticker,cik) WHERE NOT EXISTS (SELECT 1 FROM {state} X WHERE X.ticker=S.ticker AND X.cik IS DISTINCT FROM M.cik) ORDER BY S.ticker')[0]
