import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import failed_break_histdata_replay as replay
import tick_execution
class TimedReplayTests(unittest.TestCase):
 def test_independent_uses_same_tick_exits_and_costs(self):
  start=datetime(2020,12,2,8,tzinfo=timezone.utc);end=start+timedelta(seconds=60);ticks=[{'timestamp_utc':start.isoformat(),'bid':'0.7400','ask':'0.7402'},{'timestamp_utc':end.isoformat(),'bid':'0.7401','ask':'0.7403'}]
  order={'entry_utc':start.isoformat(),'deadline_utc':end.isoformat(),'side':'short','pip_size':0.0001,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2,'stop_pips':None,'target_pips':None,'max_gap_seconds':60};primary=tick_execution.simulate(ticks,order);independent=replay.independent(ticks,start,end,'short')
  self.assertTrue(all(primary[k]==independent[k] for k in independent));self.assertEqual(Decimal(independent['net_pips']),Decimal('-5.8'))
 def test_gap_is_blocked(self):
  start=datetime(2020,12,2,8,tzinfo=timezone.utc);end=start+timedelta(seconds=61);ticks=[{'timestamp_utc':start.isoformat(),'bid':'0.7400','ask':'0.7402'},{'timestamp_utc':end.isoformat(),'bid':'0.7401','ask':'0.7403'}]
  with self.assertRaisesRegex(ValueError,'quote gap'):replay.independent(ticks,start,end,'long')
if __name__=='__main__':unittest.main()
