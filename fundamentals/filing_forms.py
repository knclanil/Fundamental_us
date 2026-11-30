"""Financial forms; interim facts still require exact duration and accession."""
ANNUAL = ('10-K','20-F','40-F')
INTERIM = ('10-Q','6-K')
PERIODIC = tuple(f+s for f in ANNUAL+INTERIM for s in ('','/A'))
