"""Read-only, budget-limited discovery of existing financial data."""
import csv
import json
import os
from pathlib import Path
from datetime import datetime, timezone

MIB = 1024**2

def queries(ref, names):
    for prefix in ('', 'v52_'):
        required = ['dm_period','dm_metric','ft_period_fact','ft_financials']
        if not all(prefix+n in names for n in required):
            continue
        p,m,l,f = [ref(prefix+n) for n in required]
        base = f'''SELECT p.company_id,p.period_type,p.period_end,m.name metric,m.unit,f.value
          FROM {l} l JOIN {p} p ON l.period_id=p.period_id
          JOIN {m} m ON l.metric_id=m.metric_id JOIN {f} f ON l.fact_id=f.fact_id
          WHERE f.period_end BETWEEN DATE '1900-01-01' AND CURRENT_DATE()'''
        yield prefix+'us_metrics', f'''WITH cells AS ({base}) SELECT metric,unit,period_type,
          COUNT(DISTINCT company_id) companies,COUNT(*) observations,COUNTIF(value IS NULL) null_values,
          MIN(period_end) first_period,MAX(period_end) last_period FROM cells GROUP BY 1,2,3'''
        yield prefix+'us_integrity', f'''WITH cells AS ({base}), k AS (SELECT company_id,period_type,period_end,metric,unit,COUNT(*) n,COUNT(DISTINCT value) variants FROM cells GROUP BY 1,2,3,4,5) SELECT COUNT(*) cells,COUNTIF(n>1) duplicate_cells,COUNTIF(variants>1) conflicting_cells FROM k'''
        yield prefix+'us_company_coverage', f'''WITH cells AS ({base}) SELECT company_id,period_type,COUNT(DISTINCT metric) metrics,COUNT(DISTINCT period_end) periods,MIN(period_end) first_period,MAX(period_end) last_period FROM cells WHERE value IS NOT NULL GROUP BY 1,2'''
    required=['ft_financials','dm_metric','dm_period','dm_unit','ft_source_reference','dm_snapshot']
    if all('ind_current_'+n in names for n in required):
        f,m,p,u,r,s=[ref('ind_current_'+n) for n in required]
        base=f'''SELECT f.company_id,m.statement,m.label metric,p.frequency,p.period_end,u.code unit,f.value_text,s.retrieved,s.id snapshot_id FROM {f} f JOIN {m} m ON f.metric_id=m.id JOIN {p} p ON f.period_id=p.id JOIN {u} u ON f.unit_id=u.id JOIN {r} r ON f.id=r.fact_id JOIN {s} s ON r.snapshot_id=s.id WHERE s.status='COMPLETE' QUALIFY DENSE_RANK() OVER(PARTITION BY f.company_id,m.statement,m.label,p.frequency,p.period_end ORDER BY s.id DESC)=1'''
        yield 'india_metrics',f'''WITH cells AS ({base}) SELECT statement,metric,frequency,unit,COUNT(DISTINCT company_id) companies,COUNT(*) observations,COUNTIF(SAFE_CAST(value_text AS BIGNUMERIC) IS NULL) invalid_values,MIN(period_end) first_period,MAX(period_end) last_period,MAX(retrieved) latest_retrieval FROM cells GROUP BY 1,2,3,4'''
        yield 'india_integrity',f'''WITH cells AS ({base}), k AS (SELECT company_id,statement,metric,frequency,period_end,COUNT(*) n,COUNT(DISTINCT TO_JSON_STRING(STRUCT(unit,value_text))) variants FROM cells GROUP BY 1,2,3,4,5) SELECT COUNT(*) cells,COUNTIF(n>1) duplicate_cells,COUNTIF(variants>1) conflicting_cells FROM k'''
        yield 'india_company_coverage',f'''WITH cells AS ({base}) SELECT company_id,frequency,COUNT(DISTINCT metric) metrics,COUNT(DISTINCT period_end) periods,MIN(period_end) first_period,MAX(period_end) last_period FROM cells WHERE SAFE_CAST(value_text AS BIGNUMERIC) IS NOT NULL GROUP BY 1,2'''
    if 'market_holdings_matched' in names:
        yield 'us_holdings_mapping',f'''SELECT portfolio_id,COUNT(DISTINCT ticker) tickers,COUNT(DISTINCT IF(company_id IS NOT NULL,ticker,NULL)) matched_tickers FROM {ref('market_holdings_matched')} WHERE location='United States' AND UPPER(asset_class)='EQUITY' GROUP BY 1'''
    for prefix in ('','v52_'):
        n=prefix+'ft_source_reference'
        if n in names:
            yield prefix+'provenance',f'''SELECT COUNT(*) source_rows,COUNTIF(JSON_VALUE(provenance,'$.filed') IS NOT NULL) top_level_filed_rows FROM {ref(n)}'''

def run(client,bq,dataset,out,budget=256*MIB):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    report={'started':datetime.now(timezone.utc).isoformat(),'budget_bytes':budget,'reserved_bytes':0,'billed_bytes':0,'checks':{},'tables':[],'metadata_errors':[]}
    try:
        for item in client.list_tables(dataset):
            try:
                t=client.get_table(item.reference)
            except Exception as exc:
                report['metadata_errors'].append({'table':item.table_id,'error':str(exc)})
                print(f"Metadata error for {item.table_id}: {exc}", flush=True)
                continue
            report['tables'].append(dict(name=t.table_id,type=t.table_type,rows=t.num_rows,bytes=t.num_bytes,modified=t.modified,schema=[s.to_api_repr() for s in t.schema]))
        names={t['name'] for t in report['tables']}
        for name,sql in queries(lambda n:f'`{dataset}.{n}`',names):
            check=report['checks'][name]={}
            try:
                dry=client.query(sql,job_config=bq.QueryJobConfig(dry_run=True,use_query_cache=False))
                estimate=dry.total_bytes_processed or 0
                cap=max(10*MIB, ((estimate+MIB-1)//MIB)*MIB+10*MIB)
                check['estimated_bytes']=estimate
                if cap>min(100*MIB,budget-report['reserved_bytes']):
                    check['status']='SKIPPED_BUDGET'; continue
                report['reserved_bytes']+=cap
                job=client.query(sql,job_config=bq.QueryJobConfig(maximum_bytes_billed=cap,use_query_cache=False))
                check['job_id']=job.job_id
                rows=job.result(); fields=[s.name for s in rows.schema]
                with (out/(name+'.csv')).open('w',newline='') as stream:
                    writer=csv.DictWriter(stream,fieldnames=fields); writer.writeheader()
                    for row in rows: writer.writerow(dict(row.items()))
                report['billed_bytes']+=job.total_bytes_billed or 0
                check.update(status='OK',rows=rows.total_rows)
            except Exception as exc:
                check.update(status='ERROR',error=str(exc))
                print(f'{name}: {exc}', flush=True)
        report['status']='COMPLETE' if not report['metadata_errors'] and report['checks'] and all(c['status']=='OK' for c in report['checks'].values()) else 'PARTIAL'
    except Exception as exc:
        report.update(status='FAILED',error=str(exc),error_type=type(exc).__name__)
        print(f'Audit failed: {type(exc).__name__}: {exc}', flush=True)
    finally:
        (out/'audit.json').write_text(json.dumps(report,indent=2,default=str))
    return report

if __name__=='__main__':
    from google.cloud import bigquery as bq
    try:
        project=os.environ['GCP_PROJECT_ID'].strip()
        dataset=os.environ['BIGQUERY_DATASET'].strip()
        location=os.environ.get('BIGQUERY_LOCATION','').strip() or None
        if not project or not dataset:
            raise ValueError('GCP_PROJECT_ID and BIGQUERY_DATASET must be configured')
        dataset=dataset if '.' in dataset else project+'.'+dataset
        client=bq.Client(project=project,location=location)
        result=run(client,bq,dataset,'fundamental-audit')
    except Exception as exc:
        out=Path('fundamental-audit'); out.mkdir(exist_ok=True)
        result={'status':'FAILED','billed_bytes':0,'error':str(exc),'error_type':type(exc).__name__}
        (out/'audit.json').write_text(json.dumps(result,indent=2))
        print(f'Audit initialization failed: {type(exc).__name__}: {exc}',flush=True)
    print(result['status'],result['billed_bytes'])
    if result['status']=='FAILED': raise SystemExit(1)
