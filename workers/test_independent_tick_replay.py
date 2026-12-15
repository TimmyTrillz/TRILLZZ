import unittest
from decimal import Decimal
from independent_tick_replay import replay

ORDER={'entry_utc':'2020-12-10T08:00:00Z','deadline_utc':'2020-12-10T08:01:00Z','side':'long','pip_size':'0.0001','slippage_pips_each_fill':'0.5','commission_pips_round_trip':'1','max_gap_seconds':60,'stop_pips':10,'target_pips':20}
def quote(t,bid,ask):return {'timestamp_utc':'2020-12-10T08:'+t+'Z','bid':bid,'ask':ask}
class TickReplayTests(unittest.TestCase):
 def test_quote_gaps_and_stop_fill(self):
  result=replay([quote('00:00','1.0000','1.0002'),quote('00:10','0.9980','0.9982')],ORDER)
  self.assertEqual(result['exit_reason'],'stop');self.assertEqual(result['exit'],'0.99795');self.assertEqual(Decimal(result['net_pips']),Decimal('-24.00'))
  with self.assertRaisesRegex(ValueError,'gap'):replay([quote('00:00','1.0000','1.0002'),quote('01:00','0.9990','0.9992')],{**ORDER,'max_gap_seconds':30})
if __name__=='__main__':unittest.main()
