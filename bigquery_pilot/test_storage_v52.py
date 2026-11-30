from .storage_v52 import projection, reverse_projection

def test_lossless_projection():
    spec='fact_id:STRING,company_id:INTEGER,value:BIGNUMERIC,provenance:STRING'
    assert projection(spec)=='FROM_HEX(fact_id) AS fact_id, company_id, value, provenance'
    assert reverse_projection(spec)=='LOWER(TO_HEX(fact_id)) AS fact_id, company_id, value, provenance'
