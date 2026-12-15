import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import rsi_research as engine
class RSITests(unittest.TestCase):
 def rows(self):
  start=datetime(2020,1,2,4,15,tzinfo=timezone.utc);out=[]
  for i in range(17):
   price=Decimal('0.8')-Decimal(i)/Decimal('10000')
   out.append({'timestamp_utc':(start+timedelta(minutes=15*i)).isoformat(),'bid_close':str(price),'bid_open':str(price),'ask_open':str(price+Decimal('0.0001'))})
  return out
 def test_signal_uses_completed_prices_and_requires_contiguity(self):
  rows=self.rows();self.assertEqual(engine.eligible(rows,{'rsi_period':14}),[(15,'long')])
  rows[15]['bid_close']='9';self.assertEqual(engine.eligible(rows,{'rsi_period':14}),[(15,'long')])
  rows[16]['timestamp_utc']='2020-01-02T08:30:00+00:00';self.assertEqual(engine.eligible(rows,{'rsi_period':14}),[])
 def test_buy_pays_ask_spread_slippage_and_commission(self):
  rows=self.rows();spec={'pip_size':0.0001,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2}
  trade=engine.fill(rows,15,'long',spec);self.assertEqual(Decimal(trade['net_pips']),Decimal('-4.8'))
if __name__=='__main__':unittest.main()
