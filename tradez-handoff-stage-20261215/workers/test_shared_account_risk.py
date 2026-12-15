import unittest
from shared_account_risk import evaluate

CFG={'starting_balance_usd':5000,'daily_loss_limit_usd':100,'total_loss_limit_usd':250,'max_open_positions':3,'max_quote_gap_seconds':120}
def tick(t,b,a):return {'timestamp_utc':'2025-12-02T08:'+t+'Z','bid':b,'ask':a}
def trade(name):return {'id':name,'entry_utc':'2025-12-02T08:00:00Z','exit_utc':'2025-12-02T08:01:00Z','side':'long','units':10000,'commission_usd':0,'entry_price':'1.0002','exit_price':'0.9940'}
class SharedAccountTests(unittest.TestCase):
 def test_simultaneous_positions_breach_position_limit(self):
  ticks=[tick('00:00','1.0000','1.0002'),tick('01:00','0.9940','0.9942')]
  result=evaluate(ticks,[trade('A'),trade('B')],{**CFG,'max_open_positions':1})
  self.assertTrue(any(x['rule']=='max_open_positions' for x in result['breaches']))
 def test_rejects_favorable_execution_and_missing_coverage(self):
  ticks=[tick('00:00','1.0000','1.0002'),tick('01:00','0.9940','0.9942')]
  with self.assertRaisesRegex(ValueError,'entry fill'):evaluate(ticks,[{**trade('A'),'entry_price':'1.0000'}],CFG)
  with self.assertRaisesRegex(ValueError,'exit fill'):evaluate(ticks,[{**trade('A'),'exit_price':'0.9941'}],CFG)
  with self.assertRaisesRegex(ValueError,'quote gap'):evaluate(ticks,[trade('A')],{**CFG,'max_quote_gap_seconds':30})
 def test_no_strategy_cannot_be_called_a_pass(self):
  with self.assertRaisesRegex(ValueError,'at least one trade'):evaluate([],[],CFG)
 def test_daily_limit_resets_at_assumed_utc_midnight(self):
  first=trade('A');second={**trade('B'),'entry_utc':'2025-12-03T08:00:00Z','exit_utc':'2025-12-03T08:01:00Z'}
  ticks=[tick('00:00','1.0000','1.0002'),tick('01:00','0.9940','0.9942'),{'timestamp_utc':'2025-12-03T08:00:00Z','bid':'1.0000','ask':'1.0002'},{'timestamp_utc':'2025-12-03T08:01:00Z','bid':'0.9940','ask':'0.9942'}]
  result=evaluate(ticks,[first,second],CFG)
  self.assertEqual(result['decision'],'RESEARCH_ONLY_NOT_FUNDED_RULE_VALIDATION')
  self.assertEqual(result['final_balance_usd'],'4876.0000')
 def test_combined_open_loss_breaches_even_when_each_alone_does_not(self):
  ticks=[tick('00:00','1.0000','1.0002'),tick('00:30','0.9940','0.9942'),tick('01:00','0.9940','0.9942')]
  self.assertEqual(evaluate(ticks,[trade('A')],CFG)['decision'],'RESEARCH_ONLY_NOT_FUNDED_RULE_VALIDATION')
  result=evaluate(ticks,[trade('A'),trade('B')],CFG)
  self.assertEqual(result['decision'],'RISK_BREACH');self.assertTrue(any(x['rule']=='daily_loss' for x in result['breaches']))
 def test_missing_event_quote_fails_closed(self):
  with self.assertRaisesRegex(ValueError,'missing event'):evaluate([tick('00:00','1','1.0002')],[trade('A')],CFG)
if __name__=='__main__':unittest.main()
