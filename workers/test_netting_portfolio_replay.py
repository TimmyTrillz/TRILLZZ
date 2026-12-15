import unittest
from decimal import Decimal
from netting_portfolio_replay import replay

CFG={'starting_balance_usd':5000,'max_quote_age_seconds':90,'daily_loss_limit_usd':100,'total_loss_limit_usd':250,'leverage':30,'max_open_positions':2,'reset_baseline':'balance'}
def q(t,b='1.0000',a='1.0002'):return {'timestamp_utc':'2025-12-03T'+t+'Z','symbol':'AUDUSD','bid':b,'ask':a}
TICKS=[q('21:59:00'),q('22:00:00'),q('22:01:00')]
ORDERS=[{'id':'a','timestamp_utc':'2025-12-03T21:59:00Z','symbol':'AUDUSD','side':'buy','units':10000,'fill':'1.0002','commission_usd':0},{'id':'b','timestamp_utc':'2025-12-03T22:01:00Z','symbol':'AUDUSD','side':'sell','units':10000,'fill':'1.0000','commission_usd':0}]
SCHEDULE={'2025-12-03':{'timestamp_utc':'2025-12-03T22:00:00Z','status':'charge','source':'synthetic'}}
RATES={('AUDUSD','long','2025-12-03T22:00:00+00:00'):{'quote_per_unit':'-0.004','multiplier':3,'source':'synthetic'}}
class EventReplayTests(unittest.TestCase):
 def test_overnight_rollover_and_midnight_reset(self):
  ticks=[{'timestamp_utc':'2025-12-03T23:59:00Z','symbol':'AUDUSD','bid':'1.0000','ask':'1.0002'},{'timestamp_utc':'2025-12-04T00:00:00Z','symbol':'AUDUSD','bid':'1.0000','ask':'1.0002'},{'timestamp_utc':'2025-12-04T00:01:00Z','symbol':'AUDUSD','bid':'1.0000','ask':'1.0002'}]
  orders=[{**ORDERS[0],'timestamp_utc':'2025-12-03T23:59:00Z'},{**ORDERS[1],'timestamp_utc':'2025-12-04T00:01:00Z'}]
  schedule={'2025-12-03':{'timestamp_utc':'2025-12-03T23:59:30Z','status':'charge','source':'synthetic'},'2025-12-04':{'timestamp_utc':'2025-12-04T22:00:00Z','status':'closed','source':'synthetic'}}
  rates={('AUDUSD','long','2025-12-03T23:59:30+00:00'):{'quote_per_unit':'-0.001','multiplier':1,'source':'synthetic'}}
  result=replay(ticks,orders,CFG,schedule,rates)
  self.assertEqual(result['decision'],'RESEARCH_ONLY_NOT_FUNDED_RULE_VALIDATION');self.assertEqual(Decimal(result['final_cash_usd']),Decimal('4988'))
  self.assertEqual(len(result['rollovers']),1)
 def test_every_tick_financing_and_netting(self):
  result=replay(TICKS,ORDERS,CFG,SCHEDULE,RATES)
  self.assertEqual(result['decision'],'RISK_BREACH');self.assertGreaterEqual(result['risk_checks'],6)
  self.assertEqual(Decimal(result['rollovers'][0]['total_usd']),Decimal('-120'))
  self.assertTrue(any(x['phase']=='after_rollover' and 'daily_loss' in x['rules'] for x in result['breaches']))
  self.assertEqual(Decimal(result['final_cash_usd']),Decimal('4878'))
 def test_explicit_server_reset_boundary_and_bad_boundaries(self):
  base=replay(TICKS,ORDERS,CFG,SCHEDULE,RATES)
  configured=replay(TICKS,ORDERS,{**CFG,'reset_boundaries_utc':['2025-12-03T22:00:00Z']},SCHEDULE,RATES)
  self.assertEqual(configured['risk_checks'],base['risk_checks']+1)
  with self.assertRaisesRegex(ValueError,'duplicate or out-of-range'):replay(TICKS,ORDERS,{**CFG,'reset_boundaries_utc':['2025-12-03T22:00:00Z']*2},SCHEDULE,RATES)
 def test_missing_financing_schedule_or_rate_fails(self):
  with self.assertRaisesRegex(ValueError,'rollover schedule'):replay(TICKS,ORDERS,CFG,{},RATES)
  with self.assertRaisesRegex(ValueError,'missing explicit financing'):replay(TICKS,ORDERS,CFG,SCHEDULE,{})
 def test_quote_gaps_and_unclosed_positions_fail(self):
  with self.assertRaisesRegex(ValueError,'stale'):replay([TICKS[0],TICKS[2]],ORDERS,{**CFG,'max_quote_age_seconds':30},SCHEDULE,RATES)
  with self.assertRaisesRegex(ValueError,'remain open'):replay(TICKS,ORDERS[:1],CFG,SCHEDULE,RATES)
if __name__=='__main__':unittest.main()
