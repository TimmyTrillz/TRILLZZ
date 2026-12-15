import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import channel_dev_research as main
import channel_dev_independent as independent
class ChannelDevelopmentTests(unittest.TestCase):
 def rows(self):
  t=datetime(2020,1,2,3,tzinfo=timezone.utc);out=[]
  for i in range(25):out.append({'timestamp_utc':(t+timedelta(minutes=15*i)).isoformat(),'bid_close':'0.751' if i==19 else '0.750','bid_open':'0.7504' if i==24 else '0.7500','ask_open':'0.7505' if i==24 else '0.7501'})
  return out
 def test_independent_signal_and_costs(self):
  rows=self.rows();self.assertEqual(main.eligible(rows),[(20,'long')]);expected=main.fill(rows,20,'long');ledger,controls=independent.simulate(rows)
  self.assertEqual(ledger,[expected]);self.assertEqual(len(controls),100);self.assertEqual(Decimal(expected['net_pips']),Decimal('0.2'))
 def test_no_future_signal_and_missing_bar_excluded(self):
  rows=self.rows();rows[20]['bid_close']='9';self.assertEqual(main.eligible(rows),[(20,'long')]);rows[22]['timestamp_utc']='2020-01-02T08:45:00+00:00';self.assertEqual(main.eligible(rows),[]);self.assertEqual(independent.simulate(rows)[0],[])
if __name__=='__main__':unittest.main()
