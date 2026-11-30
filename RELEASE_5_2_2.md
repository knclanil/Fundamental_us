# 5.2.2 ranking count hotfix
Extract scalar COUNT(*) from Store.q tuple/list/Row before branching or JSON serialization. Existing checkpoints and schema unchanged. Local regression: 32 passed; live verification pending.
