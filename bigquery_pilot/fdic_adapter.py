"""Explicit regulator routing; never substitute bank call reports for issuer filings."""
CERTIFICATES = {'OZK':110,'PFBC':33539}

def missing_report(ticker):
    if ticker in CERTIFICATES:
        raise ValueError(f'FDIC_EFR_REQUIRED: {ticker} certificate {CERTIFICATES[ticker]}; verified issuer filing connector unavailable')
