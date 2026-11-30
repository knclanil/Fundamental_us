# 5.2 storage benchmark and expansion plan

This is a non-destructive first stage, not the 3,000-company collector. The existing workflow runs the shadow benchmark on relevant pushes; manual dispatch can select the legacy pilot. No new secrets. Existing tables and views remain authoritative. Shadow tables are replaced on each benchmark. Do not run against a large production dataset: the existing 100 MiB per-query cap is intended for the five-company baseline.

## Implemented
- Compact SHA-256 identifiers from 64-character hex STRING to 32-byte BYTES, without truncation or collisions introduced by conversion.
- Preserve BIGNUMERIC and full provenance strings. No financial rounding or loss of provenance.
- Nine shadow tables, round-trip comparison in both directions and row counts, original and shadow byte metadata, query consumption and failure evidence in pilot-evidence/storage_v52.json.
- Conservative 5 GiB storage preflight; 2 GiB soft migration query stop checked before each table, plus existing 100 MiB per-query cap. Not a project-wide billing cap. Metadata may lag. Existing table expiration checks remain in Store.
- BYTES key clustering omitted in shadow tables; benchmark query performance before cutover.

## Expansion plan (not implemented)
1. Verify shadow counts, values, keys, provenance, actual storage and query costs. Normalize provenance by extracting repeated document/concept fields into dimensions while retaining lossless residual JSON and dependency references. Benchmark alternative compact keys and clustering. Keep original tables until approved cutover; do not maintain two full copies indefinitely.
2. Use bundled IWV holdings dated Nov 24 2026 as a candidate seed, not a verified current top-3000 ranking. Refresh source, filter common equity/REITs, reconcile ticker aliases and SEC CIK, exclude funds/shells/foreign ADRs per policy, deduplicate issuers, rank by independently sourced issuer market capitalization, fill to 3000 from eligible candidates. Record ranking date, exclusions and share classes. Preserve predecessor CIK mappings. Do not claim exact Russell 3000 membership.
3. Build persistent acquisition queue and per-source checkpoints, with separate issuer and instrument IDs. Start with 50, then 500, 1500, 3000 automatically after stage gates. Batch 100, adapt to runtime and budgets. Use shared SEC rate limiter <=8 requests/sec, retry/backoff, isolate failures. No new API subscriptions.
4. Acquire five annual years, twenty quarters and two years of prices where available; permit shorter history for new listings. Initial SEC Company Facts pass, then targeted earnings/disclosure recovery. Keep reported/derived/estimated separate. Validate locally and quarantine accounting failures; missing metrics enter recovery queue rather than block entire issuer.
5. Implement batch writes, skip unchanged records, durable checkpoints only after successful writes, partition-aware updates, project-wide daily/monthly query accounting and preflight budget reservations. Separate daily maintenance from backfill. Keep routine replay off; test replay in validation mode.
6. Gate each expansion stage on zero duplicate keys, no precision/provenance loss, no unexplained balance-sheet discrepancies in published data, measured storage/query consumption, explicit completeness and failure reports. Target 1.5 GiB storage, warn 3 GiB, stop 5 GiB; monthly target 100 GiB, stop 500 GiB; daily target 2 GiB, stop 10 GiB. These are proposed thresholds, not enforced by this benchmark except as described above.

## Limitations
No live BigQuery test here. No provenance normalization, numeric narrowing, production cutover, scheduler or universe registration yet. No automatic expansion on this release. The shadow validation checks set equality and total row counts, not independent accounting accuracy or duplicate multiplicities. Existing five-company EPS gaps remain. Actual byte metadata can lag; do not infer savings from a zero-size shadow table immediately after creation.
