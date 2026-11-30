# BigQuery connection-test release

Based on the supplied Fundamental_us-main.zip. Existing code and workflows are preserved unchanged. This is a connection-test release, not the full BigQuery migration. Existing legacy workflows may still write to MongoDB on their original triggers; review or disable them separately if desired.

Upload the three new files to the corresponding paths in the existing repository, or merge the full archive without deleting unrelated files. Run Actions > BigQuery - Connection Test > Run workflow on main. The workflow is manual only. It uses repository secrets GCP_PROJECT_ID, GCP_SERVICE_ACCOUNT, GCP_WORKLOAD_IDENTITY_PROVIDER, BIGQUERY_DATASET and BIGQUERY_LOCATION. No key is needed. GCP_PROJECT_NUMBER is not directly needed by the test.

The test creates a uniquely named temporary table, inserts and updates one row, verifies reads, and deletes the table in a finally block. A one-hour expiration provides fallback cleanup. Each query has a 20 MiB maximum billed bytes limit; this is not an account spending cap. No MongoDB or Turso access is performed by this test. Expected cost is zero if free allowances remain.

Live authentication, billing status, dataset permissions and production migration remain unverified. Existing legacy test failures are not addressed in this release.
