import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import jpy_inside_dev as engine
import jpy_inside_independent as replay
class InsideFadeTests(unittest.TestCase):
 def rows(self):
  t=datetime(2017,1,2,7,15,tzinfo=timezone.utc);rows=[]
  for i in range(8):rows.append({'timestamp_utc':(t+timedelta(minutes=15*i)).isoformat(),'bid_open':'110.000','ask_open':'110.010','bid_close':'110.000','bid_high':'110.020','bid_low':'109.980'})
  rows[0].update({'bid_high':'110.050','bid_low':'109.950'});rows[1].update({'bid_high':'110.020','bid_low':'109.980'});rows[2].update({'bid_high':'110.030','bid_low':'109.990','bid_close':'110.000'});return rows
 def test_signal_pip_conversion_and_replay(self):
  rows=self.rows();self.assertEqual(engine.eligible(rows)[0],[(3,'short')]);ledger,controls=replay.simulate(rows);self.assertEqual(ledger,[engine.fill(rows,3,'short')]);self.assertEqual(len(controls),100);self.assertEqual(Decimal(ledger[0]['net_pips']),Decimal('-3.8'))
 def test_ambiguous_and_missing_bar(self):
  rows=self.rows();rows[2]['bid_low']='109.970';self.assertEqual(engine.eligible(rows)[0],[(3,None)]);self.assertEqual(replay.simulate(rows)[0],[])
  rows=self.rows();rows[5]['timestamp_utc']='2017-01-02T08:45:00+00:00';self.assertEqual(engine.eligible(rows)[0],[]);self.assertEqual(replay.simulate(rows)[0],[])
if __name__=='__main__':unittest.main()
