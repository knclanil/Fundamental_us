# 7.1 candidate (based on 7.0.2)
Deploy patch over 7.0.2 or use full repository. Existing expansion workflow and secrets unchanged. Audit mode remains available.

Cumulative phase caps: market 1024 MiB, financial 2304 MiB, analytics 3840 MiB, leaving 256 MiB unallocated under 4 GiB. Market may consume part of financial allowance; no guarantee of a complete batch. Audit mode retains 4 GiB. Budget exhaustion can still cause replay of a partially written financial batch.

Adds nullable financial_fingerprint to existing universe checkpoint. First successful refresh seeds a canonical SEC Company Facts + accession mapping digest. Subsequent unchanged payloads skip financial facts, period links and provenance MERGEs; master and full price history refresh remain. Digest is committed only after successful writes. Weekly polling remains, not filing-event driven. No historical rows removed.

Adds etl_v71_audit_checkpoint (one JSON row) with per-table key audit counts and UTC timestamps. Oldest/unseen tables first; checkpoint saved after each successful scan. Prior results are historical, not a current consistent snapshot. Rotation sample included. Monthly project job telemetry is best effort (permissions, 10,000 job cap, missing statistics); not a quota enforcement mechanism.

Not implemented: true filing-triggered updates, row-level changed-only writes for changed payloads, incremental price corrections, ETF mapping verification, historical holdings backfill, FPI/FDIC extraction, comprehensive financial reconciliation, additional weighted valuation/growth metrics, hard monthly quota. Local tests only; no live BigQuery validation. No destructive migration.
