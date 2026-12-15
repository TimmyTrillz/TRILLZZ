import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import failed_break_dev as engine
import failed_break_independent as independent
class FailedBreakTests(unittest.TestCase):
 def rows(self):
  t=datetime(2020,1,2,6,45,tzinfo=timezone.utc);rows=[]
  for i in range(10):rows.append({'timestamp_utc':(t+timedelta(minutes=15*i)).isoformat(),'bid_high':'0.7510','bid_low':'0.7490','bid_close':'0.7500','bid_open':'0.7500','ask_open':'0.7501'})
  rows[4]['bid_high']='0.7520';return rows
 def test_reversal_fills_and_independent_controls(self):
  rows=self.rows();signals,examined=engine.eligible(rows);self.assertEqual(signals,[(5,'short')]);self.assertEqual(examined,1)
  ledger,controls=independent.simulate(rows);self.assertEqual(ledger,[engine.fill(rows,5,'short')]);self.assertEqual(len(controls),100);self.assertEqual(Decimal(ledger[0]['net_pips']),Decimal('-3.8'))
 def test_ambiguous_two_sided_and_missing_bar(self):
  rows=self.rows();rows[4]['bid_low']='0.7480';self.assertEqual(engine.eligible(rows)[0],[(5,None)]);self.assertEqual(independent.simulate(rows)[0],[])
  rows=self.rows();rows[7]['timestamp_utc']='2020-01-02T08:45:00+00:00';self.assertEqual(engine.eligible(rows)[0],[]);self.assertEqual(independent.simulate(rows)[0],[])
if __name__=='__main__':unittest.main()
