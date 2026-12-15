import json,unittest
from datetime import datetime,timedelta,timezone
from pathlib import Path
from decimal import Decimal
import hyp_bollinger_research as engine
import hyp_bollinger_replay as independent
class HypBollingerTests(unittest.TestCase):
 def rows(self):
  start=datetime(2020,1,1,22,tzinfo=timezone.utc);rows=[]
  for i in range(30):
   price=Decimal('0.751') if i==19 else Decimal('0.750');width=Decimal('0.004') if i==17 else Decimal('0.002') if i==18 else Decimal('0.001')
   rows.append({'timestamp_utc':(start+timedelta(minutes=15*i)).isoformat(),'bid_close':str(price),'bid_open':'0.7500','ask_open':'0.7501','bid_high':str(price+width/2),'bid_low':str(price-width/2)})
  return rows
 def test_independent_replay_executes_and_prices_a_signal(self):
  spec=json.loads((Path(__file__).resolve().parents[1]/'config/hyp_fx_0001_formal_v1.json').read_text());rows=self.rows();a=engine.simulate(rows,spec);b=independent.replay_rows(rows)
  self.assertEqual(a,b);self.assertEqual(len(a),1);self.assertEqual(a[0]['side'],'short');self.assertEqual(a[0]['exit_reason'],'mean_cross_at_open')
 def test_gap_stop_can_exceed_fifty_pips(self):
  spec=json.loads((Path(__file__).resolve().parents[1]/'config/hyp_fx_0001_formal_v1.json').read_text());rows=self.rows();rows[21]['ask_open']='0.7600';a=engine.simulate(rows,spec);self.assertEqual(a,independent.replay_rows(rows));self.assertEqual(a[0]['exit_reason'],'stop_at_open');self.assertLess(Decimal(a[0]['net_pips']),Decimal('-50'))
 def test_missing_open_position_bar_fails_closed(self):
  spec=json.loads((Path(__file__).resolve().parents[1]/'config/hyp_fx_0001_formal_v1.json').read_text());rows=self.rows();rows[21]['timestamp_utc']='2020-01-02T03:30:00+00:00'
  with self.assertRaisesRegex(ValueError,'missing bar'):engine.simulate(rows,spec)
  with self.assertRaisesRegex(ValueError,'missing bar'):independent.replay_rows(rows)
if __name__=='__main__':unittest.main()
