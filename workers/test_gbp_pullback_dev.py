import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import gbp_pullback_dev as engine
import gbp_pullback_independent as replay
class PullbackTests(unittest.TestCase):
 def rows(self):
  start=datetime(2018,1,2,7,tzinfo=timezone.utc);moves=[('1.3000','1.3002'),('1.3002','1.3004'),('1.3004','1.3006'),('1.3006','1.3004')];rows=[]
  for i in range(9):
   o,c=moves[i] if i<4 else ('1.3000','1.3000')
   rows.append({'timestamp_utc':(start+timedelta(minutes=15*i)).isoformat(),'bid_open':o,'ask_open':str(Decimal(o)+Decimal('0.0001')),'bid_close':c})
  return rows
 def test_completed_signal_and_independent_replay(self):
  rows=self.rows();self.assertEqual(engine.eligible(rows)[0],[(4,'long')]);ledger,controls=replay.simulate(rows);self.assertEqual(ledger,[engine.fill(rows,4,'long')]);self.assertEqual(len(controls),100);self.assertEqual(Decimal(ledger[0]['net_pips']),Decimal('-3.8'))
 def test_no_future_close_and_gap_exclusion(self):
  rows=self.rows();rows[4]['bid_close']='99';self.assertEqual(engine.eligible(rows)[0],[(4,'long')]);rows[6]['timestamp_utc']='2018-01-02T08:45:00+00:00';self.assertEqual(engine.eligible(rows)[0],[]);self.assertEqual(replay.simulate(rows)[0],[])
if __name__=='__main__':unittest.main()
