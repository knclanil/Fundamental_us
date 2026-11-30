"""Manual, isolated BigQuery smoke test; never accesses production tables."""
import os
import re
from datetime import datetime, timedelta, timezone


def run(client, bq, env):
    project, dataset, location = (env[k] for k in ('GCP_PROJECT_ID', 'BIGQUERY_DATASET', 'BIGQUERY_LOCATION'))
    if not re.fullmatch(r'[a-z][a-z0-9-]+', project) or not re.fullmatch(r'[A-Za-z0-9_]+', dataset):
        raise ValueError('Invalid project or dataset identifier')
    suffix = '_'.join(env[k] for k in ('GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT'))
    if not re.fullmatch(r'\d+_\d+', suffix):
        raise ValueError('Invalid run identifier')
    dataset_id = f'{project}.{dataset}'
    table_id = f'{dataset_id}._connection_test_{suffix}'
    def query(sql):
        return list(client.query(sql, job_config=bq.QueryJobConfig(maximum_bytes_billed=20*1024*1024)).result())
    if query('SELECT 1 AS connection_ok')[0].connection_ok != 1:
        raise RuntimeError('Query verification failed')
    print('PASS: Authentication and query execution')
    ds = client.get_dataset(dataset_id)
    if ds.location.upper() != location.upper():
        raise RuntimeError('Dataset location mismatch')
    print('PASS: Dataset access and location')
    print('Default table expiration (ms):', ds.default_table_expiration_ms)
    print('Default partition expiration (ms):', ds.default_partition_expiration_ms)
    table = bq.Table(table_id, schema=[bq.SchemaField('id', 'INTEGER'), bq.SchemaField('status', 'STRING')])
    table.expires = datetime.now(timezone.utc) + timedelta(hours=1)
    client.create_table(table)
    try:
        print('PASS: Table creation')
        query(f"INSERT INTO `{table_id}` (id, status) VALUES (1, 'SUCCESS')")
        print('PASS: Data insertion')
        rows = query(f'SELECT id, status FROM `{table_id}`')
        if len(rows) != 1 or rows[0].id != 1 or rows[0].status != 'SUCCESS':
            raise RuntimeError('Read verification failed')
        print('PASS: Data retrieval')
        query(f"UPDATE `{table_id}` SET status = 'VERIFIED' WHERE id = 1")
        rows = query(f'SELECT status FROM `{table_id}`')
        if len(rows) != 1 or rows[0].status != 'VERIFIED':
            raise RuntimeError('Update verification failed')
        print('PASS: Data update')
    finally:
        client.delete_table(table_id, not_found_ok=True)
        print('PASS: Test table deleted')
    print('BIGQUERY CONNECTION TEST SUCCESSFUL')


def main():
    from google.cloud import bigquery
    client = bigquery.Client(project=os.environ['GCP_PROJECT_ID'], location=os.environ['BIGQUERY_LOCATION'])
    run(client, bigquery, os.environ)


if __name__ == '__main__':
    main()
