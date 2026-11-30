from .expansion import binary_row,candidates
import base64

def test_binary_lossless():
    h='ab'*32
    assert base64.b64decode(binary_row({'fact_id':h,'value':'1.123456789012345'})['fact_id']).hex()==h
    assert binary_row({'value':'1.123456789012345'})['value']=='1.123456789012345'

def test_exchange_filter():
    assert candidates({'fields':['cik','ticker','exchange'],'data':[[1,'A','NYSE'],[2,'B','OTC']]})=={'A':1}


def test_count_result_is_scalar_and_json_serializable():
    import json
    from .expansion import count_result
    class Row:
        def __init__(self, value): self.value = value
        def __getitem__(self, index):
            assert index == 0
            return self.value
    for n in (0, 250):
        remaining = count_result(([Row(n)], None))
        assert remaining == n
        assert bool(remaining) == bool(n)
        assert json.loads(json.dumps({'ranking_remaining': remaining})) == {'ranking_remaining': n}
