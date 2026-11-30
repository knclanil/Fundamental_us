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
    def test_normalizer_diagnostics_not_financial_facts(self):
        from fundamentals.balance_sheet import enrich_balance_sheet
        metrics={'assets':100,'liabilities':70,'equity':30}
        enrich_balance_sheet(metrics)
        self.assertIs(metrics['is_balance_sheet_reconciled'],True)
        metrics.update(scale_error=False,liabilities_derivation_candidate=70)
        row=dict(period_type='annual',period_end='2025-09-27',fiscal_year=2025,fiscal_period='FY',metrics=metrics)
        diagnostics=[]
        with patch('bigquery_pilot.model.normalize',return_value=[row]):
            data=financial_rows({'cik':320193},date(2026,11,30),diagnostics)
        self.assertEqual({m['name'] for m in data['dm_metric']},{'assets','liabilities','equity'})
        self.assertEqual(len(diagnostics),4)
    def test_invalid_financial_values_fail_with_context(self):
        for value in (True,'bad','NaN','Infinity',{}):
            row=dict(period_type='annual',period_end='2025-09-27',fiscal_year=2025,fiscal_period='FY',metrics={'revenue':value})
            with patch('bigquery_pilot.model.normalize',return_value=[row]):
                with self.assertRaisesRegex(ValueError,'revenue.*2025-09-27'):
                    financial_rows({'cik':320193},date(2026,11,30))
