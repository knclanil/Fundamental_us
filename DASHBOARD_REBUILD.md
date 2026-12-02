# Dashboard rebuild
Run `streamlit run frontend/app.py` from repository root. Existing dashboard-data reader is retained. Run the existing warehouse collection and publication workflow to refresh the snapshot. Old snapshots are explicitly flagged because their dates may have been filtered by benchmarks.

New navigation: Global, USA, India, Wiki. All available exposures are shown by default, with selection and numeric ranking. New absolute return calculations are independent of benchmarks and cumulative. Historical ranking uses weekly dates. Legacy relative metrics remain for compatibility with existing backend consumers.

Global mapping changes are candidate mappings based on instrument descriptions, not an issuer-verified benchmark audit. BNDW and SLV require fresh acquisition. REET is a listed REIT proxy, not a comprehensive equity real-estate sector index. Global factors have mixed geographic universes; names disclose this. ISZE remains disabled in collection and appears unavailable unless data exists. No missing observations are synthesized. Live data, issuer benchmarks, and factor coverage still require verification. Existing backend and publication extras remain intact.
