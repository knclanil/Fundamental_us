# 5.0.0 pilot collector hotfix
Replaced the accidentally self-importing legacy collector with dependency-free compatibility helpers. Existing tests unchanged; three regression tests added. Automatic pilot trigger includes these repair files. No changes to BigQuery schema, acquisition or existing MongoDB workflows.
Local validation: 12 targeted tests passed (9 legacy and 3 pilot); compilation and workflow YAML parsing passed. Full suite collection remains blocked locally by missing pymongo and duckdb; CI must verify the full suite. No live database operations performed.
