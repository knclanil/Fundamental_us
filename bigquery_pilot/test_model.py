import unittest
from datetime import date
from unittest.mock import patch
import pandas as pd
from .model import financial_rows,price_rows
class PilotTests(unittest.TestCase):
    def test_instant_shared_and_replay(self):
        rows=[dict(period_type=k,period_end='2025-09-27',fiscal_year=2025,fiscal_period=f,metrics={'assets':100,'revenue':v},metric_sources={}) for k,f,v in [('annual','FY',90),('quarterly','Q4',25)]]
        with patch('bigquery_pilot.model.normalize',return_value=rows):
            a=financial_rows({'cik':320193},date(2026,11,29)); b=financial_rows({'cik':320193},date(2026,11,29))
        self.assertEqual(a,b); self.assertEqual(len(a['ft_financials']),3); self.assertEqual(len(a['ft_period_fact']),4)
    def test_prices(self):
        f=pd.DataFrame([{'Open':10,'High':12,'Low':9,'Close':11,'Adj Close':10,'Volume':100,'Dividends':.2}],index=pd.to_datetime(['2025-01-02']))
        p,a=price_rows(f,date(2025,1,1),date(2025,1,3)); self.assertEqual(len(p),1); self.assertEqual(len(a),1)
        f.loc[:,'High']=8
        with self.assertRaises(ValueError):price_rows(f,date(2025,1,1),date(2025,1,3))
    def test_wrong_cik(self):
        with self.assertRaises(ValueError):financial_rows({'cik':1},date.today())
