import unittest
from decimal import Decimal
from portfolio_risk_multi import audit

CFG={'starting_balance_usd':5000,'daily_loss_limit_usd':100,'total_loss_limit_usd':250,'max_open_positions':3,'max_quote_age_seconds':60,'max_notional_usd':100000,'leverage':30,'account_mode':'hedging','reset_timezone':'UTC'}
def q(time,symbol,bid,ask):return {'timestamp_utc':'2025-12-02T08:'+time+'Z','symbol':symbol,'bid':bid,'ask':ask}
def tr(name,symbol):return {'id':name,'symbol':symbol,'entry_utc':'2025-12-02T08:00:00Z','exit_utc':'2025-12-02T08:01:00Z','side':'long','units':10000,'commission_usd':0,'entry_price':'1.0002','exit_price':'0.9940'}
class PortfolioTests(unittest.TestCase):
 def test_inverse_quote_converts_loss_conservatively(self):
  ticks=[q('00:00','USDJPY','150.00','150.02'),q('01:00','USDJPY','149.00','149.02')]
  order={**tr('J','USDJPY'),'entry_price':'150.02','exit_price':'149.00'}
  report=audit(ticks,[order],CFG)
  self.assertAlmostEqual(float(Decimal(report['final_balance_usd'])),5000-10200/149,places=6)
 def test_missing_conversion_fails_closed(self):
  ticks=[q('00:00','EURJPY','150','150.02'),q('01:00','EURJPY','149','149.02')]
  order={**tr('J','EURJPY'),'entry_price':'150.02','exit_price':'149'}
  with self.assertRaisesRegex(ValueError,'missing conversion'):audit(ticks,[order],CFG)
 def test_two_pairs_combined_loss(self):
  ticks=[q('00:00','AUDUSD','1','1.0002'),q('00:00','EURUSD','1','1.0002'),q('01:00','AUDUSD','0.9940','0.9942'),q('01:00','EURUSD','0.9940','0.9942')]
  report=audit(ticks,[tr('A','AUDUSD'),tr('B','EURUSD')],CFG)
  self.assertEqual(report['decision'],'RISK_BREACH');self.assertTrue(any(x['rule']=='daily_loss' for x in report['breaches']))
 def test_stale_price_and_missing_exact_event_fail_closed(self):
  ticks=[q('00:00','AUDUSD','1','1.0002'),q('00:00','EURUSD','1','1.0002'),q('01:00','AUDUSD','0.9940','0.9942')]
  with self.assertRaisesRegex(ValueError,'stale position quote'):audit(ticks,[tr('A','AUDUSD'),tr('B','EURUSD')],{**CFG,'max_quote_age_seconds':30})
  with self.assertRaisesRegex(ValueError,'missing exact exit quote'):audit(ticks,[tr('A','AUDUSD'),tr('B','EURUSD')],CFG)
 def test_notional_and_margin_breaches(self):
  ticks=[q('00:00','AUDUSD','1','1.0002'),q('01:00','AUDUSD','0.9940','0.9942')]
  r=audit(ticks,[tr('A','AUDUSD')],{**CFG,'max_notional_usd':5000,'leverage':1})
  self.assertTrue({'margin','max_notional'}.issubset({x['rule'] for x in r['breaches']}))
 def test_rejects_unsupported_currency_and_netting(self):
  with self.assertRaises(ValueError):audit([], [tr('A','USDJPY')],CFG)
  with self.assertRaises(ValueError):audit([], [tr('A','AUDUSD')],{**CFG,'account_mode':'netting'})
if __name__=='__main__':unittest.main()
