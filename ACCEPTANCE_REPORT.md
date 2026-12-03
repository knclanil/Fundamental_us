# Consolidated dashboard update — verification report
Baseline: user-supplied Fundamental_us-main (5).zip. No production data fabricated or database migrations executed.

Local evidence: `python -m pytest -q rotation frontend/test_dashboard_navigation.py` (18 passed, 2 skipped). Streamlit and PyArrow unavailable; dependency installation failed. No GitHub push, warehouse connection, publication, live deployment or scheduled run verified.

| ID | Implementation status | Test status / evidence | Remaining issue |
|---|---|---|---|
| AC-01 | PARTIAL | Navigation regression updated; skipped | Browser validation |
| AC-02 | PARTIAL | Existing ten routes preserved | All routes need UI execution |
| AC-03 | PARTIAL | Scheduled market mode, incremental US/global prices | Source refresh and publication not executed; India incremental behavior not audited |
| AC-04 | BLOCKED | Existing manifest polling preserved | Unattended execution not verified |
| AC-05 | PARTIAL | Durable session preference keys | Browser test; URL persistence absent |
| AC-06 | PARTIAL | Calendar unit tests pass | Common market as-of and UI tests pending |
| AC-07 | PARTIAL | Asset registry and group selectors | Aggregate analysis levels and collapsible quilt groups absent |
| AC-08 | PARTIAL | Capitalization registry unit test passes | Actual history not acquired |
| AC-09 | PARTIAL | Existing global allowlist test passes | Independent source validation pending |
| AC-10 | PARTIAL | India eligibility tests pass | Full source audit pending |
| AC-11 | PARTIAL | Shared benchmark variable; relative math tested | India TRI not available/verified; price-index fallback explicitly disclosed |
| AC-12 | PARTIAL | Existing arrow implementation retained; toggle added | Visual test pending |
| AC-13 | PARTIAL | Shared highlight applied to bars, quilt, RRG and history | UI validation pending |
| AC-14 | PARTIAL | Opacity styling preserves available traces | UI validation pending |
| AC-15 | PARTIAL | No top-N limit | Full warehouse coverage not verified |
| AC-16 | PARTIAL | Expanded descriptive US names | Full naming audit pending |
| AC-17 | PARTIAL | Return tests pass; quilt N/A | Historical pair-specific base dates retained and disclosed |
| AC-18 | PARTIAL | Publication timestamp and per-exposure missing/stale screening | Exchange calendars and workflow failure status absent |
| AC-19 | PARTIAL | Benchmark and calendar documentation updated | Complete Wiki not finished |
| AC-20 | BLOCKED | Local unit tests pass; UI/parquet skipped | Integration, live and operational validation outstanding |

## Deployment
Review changes against current main, merge the ZIP contents (preserve repository secrets and history), and allow Dashboard UI regression to run. Run Fundamental Global workflow in `market` mode to verify acquisition and publication. Existing GCP credentials, warehouse migration and query budgets remain required. `GLOBAL_ENABLED=false` and `DASHBOARD_PUBLISH=false` now explicitly opt out; unset values enable scheduled operation. Four UTC market runs daily and a weekly full sweep retain maintenance. Incremental downloads overlap 14 calendar days; initial backfill remains five years. This does not repair older gaps or historical adjusted-price revisions. The existing source date checkpoint can defer intraday updates until the next UTC day. No schedule timing or source completeness guarantee is made.

This is a partial implementation, not a production acceptance sign-off. Candidate instruments are not independently verified. Existing publication integrity checks remain; complete freshness gating and last-good recovery across all failure modes remain outstanding.
