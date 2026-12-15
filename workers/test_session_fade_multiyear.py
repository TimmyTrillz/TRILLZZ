import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import session_fade_multiyear as engine
import session_fade_independent as replay
class SessionFadeTests(unittest.TestCase):
 def rows(self):
  t=datetime(2018,1,2,0,tzinfo=timezone.utc);rows=[]
  for i in range(37):rows.append({'timestamp_utc':(t+timedelta(minutes=15*i)).isoformat(),'bid_open':'110.000','ask_open':'110.010','bid_high':'110.100','bid_low':'109.900','bid_close':'110.200' if i==31 else '110.000'})
  return rows
 def test_signal_fills_and_controls_independently_replay(self):
  rows=self.rows();pool,examined=engine.opportunities(rows,2018);self.assertEqual(pool,[(32,'short')]);self.assertEqual(examined,1);trades,controls=replay.simulate(rows,2018);self.assertEqual(trades,[engine.fill(rows,32,'short')]);self.assertEqual(len(controls),100);self.assertEqual(Decimal(trades[0]['net_pips']),Decimal('-3.8'))
 def test_future_close_not_signal_and_gaps_block(self):
  rows=self.rows();rows[32]['bid_close']='999';self.assertEqual(engine.opportunities(rows,2018)[0],[(32,'short')]);rows[34]['timestamp_utc']='2018-01-02T08:45:00+00:00';self.assertEqual(engine.opportunities(rows,2018)[0],[]);self.assertEqual(replay.simulate(rows,2018)[0],[])
if __name__=='__main__':unittest.main()
