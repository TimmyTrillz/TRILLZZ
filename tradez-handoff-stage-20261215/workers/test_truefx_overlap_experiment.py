import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
import truefx_overlap_experiment as exp
class SignalTests(unittest.TestCase):
 def test_two_sources_direction_and_insufficient_window(self):
  t=datetime(2025,12,2,8,tzinfo=timezone.utc);bars={t+timedelta(minutes=15*j):{'high':Decimal('1.01'),'low':Decimal('0.99'),'close':Decimal('1')} for j in range(-5,5)}
  bars[t-timedelta(minutes=15)]['high']=Decimal('1.02');self.assertEqual(exp.ev_signal(bars,t),'short');self.assertEqual(exp.truefx_signal(bars,t),'short')
  bars[t-timedelta(minutes=15)]['low']=Decimal('0.98');self.assertEqual(exp.ev_signal(bars,t),'none');self.assertEqual(exp.truefx_signal(bars,t),'none')
  del bars[t+timedelta(minutes=15)];self.assertEqual(exp.ev_signal(bars,t),'MISSING_BARS');self.assertEqual(exp.truefx_signal(bars,t),'MISSING_BARS')
if __name__=='__main__':unittest.main()
