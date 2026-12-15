import unittest
from decimal import Decimal
from financing_stress import apply
class FinancingTests(unittest.TestCase):
 def test_explicit_triple_charge_and_credit(self):
  positions={'AUDUSD':{'units':10000},'EURUSD':{'units':-20000}}
  when='2025-12-03T22:00:00Z';key='2025-12-03T22:00:00+00:00'
  rates={('AUDUSD','long',key):{'quote_per_unit':'-0.00001','multiplier':3,'source':'synthetic'},('EURUSD','short',key):{'quote_per_unit':'0.00002','multiplier':1,'source':'synthetic'}}
  report=apply(positions,when,rates,lambda amount,currency,t:amount)
  self.assertEqual(Decimal(report['total_usd']),Decimal('0.1'));self.assertEqual(report['decision'],'RESEARCH_ONLY_NOT_BROKER_VERIFIED')
 def test_missing_or_unattributed_rate_fails(self):
  positions={'AUDUSD':{'units':10000}}
  with self.assertRaisesRegex(ValueError,'missing'):apply(positions,'2025-12-03T22:00:00Z',{},lambda a,c,t:a)
  rates={('AUDUSD','long','2025-12-03T22:00:00+00:00'):{'quote_per_unit':'0','multiplier':3,'source':''}}
  with self.assertRaises(ValueError):apply(positions,'2025-12-03T22:00:00Z',rates,lambda a,c,t:a)
if __name__=='__main__':unittest.main()
