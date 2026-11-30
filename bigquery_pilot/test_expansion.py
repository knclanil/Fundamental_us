from .expansion import binary_row,candidates
import base64

def test_binary_lossless():
    h='ab'*32
    assert base64.b64decode(binary_row({'fact_id':h,'value':'1.123456789012345'})['fact_id']).hex()==h
    assert binary_row({'value':'1.123456789012345'})['value']=='1.123456789012345'

def test_exchange_filter():
    assert candidates({'fields':['cik','ticker','exchange'],'data':[[1,'A','NYSE'],[2,'B','OTC']]})=={'A':1}
