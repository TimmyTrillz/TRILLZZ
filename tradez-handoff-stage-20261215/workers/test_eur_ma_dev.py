import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import eur_ma_dev as engine
import eur_ma_independent as independent
class MACrossoverTests(unittest.TestCase):
 def rows(self):
  start=datetime(2019,1,1,23,45,tzinfo=timezone.utc);rows=[]
  for i in range(38):rows.append({'timestamp_utc':(start+timedelta(minutes=15*i)).isoformat(),'bid_close':'0.751' if i==32 else '0.750','bid_open':'0.7504' if i==37 else '0.7500','ask_open':'0.7505' if i==37 else '0.7501'})
  return rows
 def test_completed_cross_and_independent_replay(self):
  rows=self.rows();self.assertEqual(engine.eligible(rows)[0],[(33,'long')]);ledger,controls=independent.simulate(rows);self.assertEqual(ledger,[engine.fill(rows,33,'long')]);self.assertEqual(Decimal(ledger[0]['net_pips']),Decimal('0.2'));self.assertEqual(len(controls),100)
 def test_missing_bar_and_future_close(self):
  rows=self.rows();rows[33]['bid_close']='99';self.assertEqual(engine.eligible(rows)[0],[(33,'long')]);rows[35]['timestamp_utc']='2019-01-02T08:45:00+00:00';self.assertEqual(engine.eligible(rows)[0],[]);self.assertEqual(independent.simulate(rows)[0],[])
if __name__=='__main__':unittest.main()
