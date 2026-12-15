import unittest
from tick_execution import simulate

ORDER={'entry_utc':'2025-12-02T08:00:00Z','deadline_utc':'2025-12-02T08:01:00Z','side':'long','pip_size':'0.0001','slippage_pips_each_fill':'0.5','commission_pips_round_trip':'1','max_gap_seconds':60,'stop_pips':10,'target_pips':20}
def tick(t,bid,ask):return {'timestamp_utc':'2025-12-02T08:'+t+'Z','bid':bid,'ask':ask}
class TickExecutionTests(unittest.TestCase):
 def test_entry_spread_can_trigger_immediate_stop(self):
  result=simulate([tick('00:00','1.0000','1.0020')],{**ORDER,'stop_pips':10})
  self.assertEqual(result['exit_reason'],'stop');self.assertEqual(result['entry_utc'],result['exit_utc'])
 def test_stop_gap_executes_at_real_quote(self):
  result=simulate([tick('00:00','1.0000','1.0002'),tick('00:10','0.9980','0.9982')],ORDER)
  self.assertEqual(result['exit_reason'],'stop');self.assertEqual(result['exit'],'0.99795');self.assertLess(float(result['net_pips']),-10)
 def test_short_uses_bid_entry_and_ask_exit(self):
  order={**ORDER,'side':'short','stop_pips':None,'target_pips':None}
  result=simulate([tick('00:00','1.0000','1.0002'),tick('01:00','0.9990','0.9992')],order)
  self.assertEqual(result['entry'],'0.99995');self.assertEqual(result['exit'],'0.99925');self.assertEqual(result['exit_reason'],'time')
 def test_quote_gap_fails_closed(self):
  with self.assertRaisesRegex(ValueError,'gap'):simulate([tick('00:00','1','1.0002'),tick('01:00','1','1.0002')],{**ORDER,'max_gap_seconds':30})
 def test_rejects_crossed_and_out_of_order(self):
  with self.assertRaises(ValueError):simulate([tick('00:00','1.1','1.0')],ORDER)
  with self.assertRaisesRegex(ValueError,'out-of-order'):simulate([tick('00:05','1','1.0002'),tick('00:04','1','1.0002')],ORDER)
if __name__=='__main__':unittest.main()
