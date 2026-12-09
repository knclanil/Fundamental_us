"""Read-only, budget-limited discovery of existing financial data."""
import csv
import json
import os
from pathlib import Path
from datetime import datetime, timezone

MIB = 1024**2

def coverage(base):
    # One warehouse scan per namespace; aggregate financial cells before rollups.
    return f"""WITH raw AS ({base}), cells AS (
      SELECT company_id,frequency,period_end,statement,metric,unit,
      COUNT(*) observations,COUNT(DISTINCT value) variants,COUNTIF(value IS NULL) invalid
      FROM raw GROUP BY 1,2,3,4,5,6)
      SELECT CASE WHEN GROUPING(company_id)=0 THEN 'company_metric'
        WHEN GROUPING(metric)=0 THEN 'metric' ELSE 'integrity' END report_type,
      company_id,frequency,statement,metric,unit,COUNT(*) cells,
      COUNT(DISTINCT company_id) companies,SUM(observations) observations,
      COUNTIF(observations>1) duplicate_cells,COUNTIF(variants>1) conflicting_cells,
      SUM(invalid) invalid_values,COUNTIF(variants=1 AND invalid=0) valid_cells,
      MIN(IF(variants=1 AND invalid=0,period_end,NULL)) first_period,
      MAX(IF(variants=1 AND invalid=0,period_end,NULL)) last_period
      FROM cells GROUP BY GROUPING SETS ((company_id,frequency,statement,metric,unit),
      (frequency,statement,metric,unit),())"""

def queries(ref, names, detailed=False):
    for prefix in ('v52_', '') if detailed else ('v52_',):
        required=['dm_period','dm_metric','ft_period_fact','ft_financials']
        if not all(prefix+n in names for n in required): continue
        p,m,l,f=[ref(prefix+n) for n in required]
        base=f"""SELECT p.company_id,p.period_type frequency,p.period_end,'' statement,
          m.name metric,m.unit,f.value FROM {l} l JOIN {p} p ON l.period_id=p.period_id
          JOIN {m} m ON l.metric_id=m.metric_id JOIN {f} f ON l.fact_id=f.fact_id
          WHERE f.period_end BETWEEN DATE '1900-01-01' AND CURRENT_DATE()"""
        yield prefix+'us_coverage',coverage(base)
    required=['ft_financials','dm_metric','dm_period','dm_unit','ft_source_reference','dm_snapshot']
    if all('ind_current_'+n in names for n in required):
        f,m,p,u,r,s=[ref('ind_current_'+n) for n in required]
        base=f'''SELECT f.company_id,m.statement,m.label metric,p.frequency,p.period_end,u.code unit,f.value_text,s.retrieved,s.id snapshot_id FROM {f} f JOIN {m} m ON f.metric_id=m.id JOIN {p} p ON f.period_id=p.id JOIN {u} u ON f.unit_id=u.id JOIN {r} r ON f.id=r.fact_id JOIN {s} s ON r.snapshot_id=s.id WHERE s.status='COMPLETE' QUALIFY DENSE_RANK() OVER(PARTITION BY f.company_id,m.statement,m.label,p.frequency,p.period_end ORDER BY s.id DESC)=1'''
        yield 'india_coverage',coverage(f"SELECT company_id,frequency,SAFE_CAST(period_end AS DATE) period_end,statement,metric,unit,SAFE_CAST(value_text AS BIGNUMERIC) value FROM ({base})")
    if {'market_holdings_current','v52_dm_instrument'} <= names:
        yield 'us_holdings_mapping',f"""WITH identities AS (SELECT REPLACE(UPPER(TRIM(ticker)),'.','-') ticker,
          COUNT(DISTINCT company_id) candidates,MIN(company_id) company_id FROM {ref('v52_dm_instrument')} GROUP BY 1)
          SELECT DISTINCT h.portfolio_id,h.as_of,h.ticker,IF(i.candidates=1,i.company_id,NULL) company_id,
          COALESCE(i.candidates,0) candidates FROM {ref('market_holdings_current')} h LEFT JOIN identities i
          ON REPLACE(UPPER(TRIM(h.ticker)),'.','-')=i.ticker WHERE h.location='United States' AND UPPER(h.asset_class)='EQUITY' AND NULLIF(TRIM(h.ticker),'') IS NOT NULL"""
    if all('ind_current_'+n in names for n in ('ft_index_event','ft_index_snapshot','dm_company','dm_index')):
        e,s,c,i=[ref('ind_current_'+n) for n in ('ft_index_event','ft_index_snapshot','dm_company','dm_index')]
        yield 'india_holdings_mapping',f"""WITH events AS (SELECT e.company_id,s.index_id,s.observed,e.present FROM {e} e JOIN {s} s ON s.id=e.snapshot_id WHERE s.status='COMPLETE' QUALIFY ROW_NUMBER() OVER(PARTITION BY e.company_id,s.index_id ORDER BY s.observed DESC,s.id DESC)=1)
          SELECT DISTINCT i.code portfolio_id,e.observed as_of,c.symbol ticker,c.id company_id,1 candidates FROM events e JOIN {c} c ON c.id=e.company_id JOIN {i} i ON i.id=e.index_id WHERE e.present=1 AND (UPPER(i.category) IN ('SECTOR','FACTOR') OR i.code IN ('NIFTY_100','NIFTY_MIDCAP_150','NIFTY_SMALLCAP_250')) AND NULLIF(TRIM(c.symbol),'') IS NOT NULL"""
    if detailed and 'v52_ft_source_reference' in names:
        yield 'v52_provenance',f"SELECT COUNT(*) source_rows,COUNTIF(SAFE_CAST(JSON_VALUE(provenance,'$.filed') AS DATE) IS NOT NULL) top_level_filed_rows FROM {ref('v52_ft_source_reference')}"

def run(client,bq,dataset,out,budget=1024*MIB,detailed=False):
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
            report['tables'].append(dict(name=t.table_id,type=t.table_type,rows=t.num_rows,bytes=t.num_bytes,modified=t.modified,schema=[s.to_api_repr() for s in t.schema],view_query=getattr(t,"view_query",None)))
        names={t['name'] for t in report['tables']}
        for name,sql in queries(lambda n:f'`{dataset}.{n}`',names,detailed):
            check=report['checks'][name]={}
            try:
                dry=client.query(sql,job_config=bq.QueryJobConfig(dry_run=True,use_query_cache=False))
                estimate=dry.total_bytes_processed or 0
                cap=max(80*MIB, ((estimate+MIB-1)//MIB)*MIB+80*MIB)
                check['estimated_bytes']=estimate
                if cap>min(1024*MIB,budget-report['reserved_bytes']):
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
        from .fundamental_readiness import summarize
        summarize(out,report)
        report['status']='COMPLETE' if not report['metadata_errors'] and report.get('required_checks_present') and all(c['status']=='OK' for c in report['checks'].values()) else 'PARTIAL'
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
        detailed=os.environ.get('AUDIT_DETAILED','false').lower()=='true'
        result=run(client,bq,dataset,'fundamental-audit',budget=(2048 if detailed else 1024)*MIB,detailed=detailed)
    except Exception as exc:
        out=Path('fundamental-audit'); out.mkdir(exist_ok=True)
        result={'status':'FAILED','billed_bytes':0,'error':str(exc),'error_type':type(exc).__name__}
        (out/'audit.json').write_text(json.dumps(result,indent=2))
        print(f'Audit initialization failed: {type(exc).__name__}: {exc}',flush=True)
    print(result['status'],result['billed_bytes'])
    if result['status']=='FAILED': raise SystemExit(1)
