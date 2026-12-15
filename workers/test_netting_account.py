import unittest
from decimal import Decimal
from netting_account import NettingAccount
class NettingAccountTests(unittest.TestCase):
 def test_netting_conversion_and_explicit_financing(self):
  a=NettingAccount(5000,60);time='2025-12-03T22:00:00Z'
  a.quote('USDJPY','150.00','150.02',time);a.execute('USDJPY','buy',10000,'150.02',1,time)
  rates={('USDJPY','long','2025-12-03T22:00:00+00:00'):{'quote_per_unit':'-0.015','multiplier':3,'source':'synthetic'}}
  cost=a.rollover(time,rates);self.assertEqual(Decimal(cost['total_usd']),Decimal(-450)/Decimal(150))
  a.quote('USDJPY','149.00','149.02','2025-12-03T22:00:30Z')
  r=a.execute('USDJPY','sell',15000,'149.00',1,'2025-12-03T22:00:30Z')
  self.assertEqual(Decimal(r['net_units']),Decimal(-5000));self.assertEqual(Decimal(r['realized_usd']),Decimal(-10200)/Decimal(149))
  self.assertLess(a.equity('2025-12-03T22:00:30Z'),Decimal(5000))
 def test_missing_swap_or_conversion_does_not_mutate(self):
  a=NettingAccount(5000,30);t='2025-12-03T22:00:00Z';a.quote('EURJPY',150,150.02,t)
  with self.assertRaisesRegex(ValueError,'missing conversion'):a.execute('EURJPY','buy',10000,'150.02',0,t)
  self.assertEqual(a.book.positions,{});self.assertEqual(a.cash,Decimal(5000))
  a.quote('USDJPY',150,150.02,t);a.execute('EURJPY','buy',10000,'150.02',0,t)
  before=a.cash
  with self.assertRaisesRegex(ValueError,'missing explicit'):a.rollover(t,{})
  self.assertEqual(a.cash,before)
 def test_financing_can_trigger_shared_risk_breach(self):
  a=NettingAccount(5000,60);t='2025-12-03T22:00:00Z';a.quote('AUDUSD','1.0000','1.0002',t)
  a.execute('AUDUSD','buy',10000,'1.0002',0,t)
  rates={('AUDUSD','long','2025-12-03T22:00:00+00:00'):{'quote_per_unit':'-0.004','multiplier':3,'source':'synthetic'}}
  a.rollover(t,rates)
  risk=a.risk(t,{'initial_balance_usd':5000,'daily_baseline_usd':5000,'daily_loss_limit_usd':100,'total_loss_limit_usd':250,'leverage':30,'max_open_positions':2})
  self.assertEqual(risk['decision'],'RISK_BREACH');self.assertIn('daily_loss',risk['breaches'])
 def test_stale_conversion_fails_closed(self):
  a=NettingAccount(5000,30);t='2025-12-03T22:00:00Z'
  a.quote('EURJPY','150','150.02',t);a.quote('USDJPY','150','150.02',t)
  a.execute('EURJPY','buy',10000,'150.02',0,t)
  later='2025-12-03T22:00:31Z';a.quote('EURJPY','150','150.02',later)
  with self.assertRaisesRegex(ValueError,'stale or future'):a.equity(later)
if __name__=='__main__':unittest.main()
