import unittest
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from histdata_signal_crosscheck import signal
class SignalCrosscheckTests(unittest.TestCase):
 def test_upside_failure_and_two_sided_ambiguity(self):
  t=datetime(2020,12,2,8,tzinfo=timezone.utc);bars={t+timedelta(minutes=15*j):{'high':Decimal('1.01'),'low':Decimal('0.99'),'close':Decimal('1')} for j in range(-5,5)}
  bars[t-timedelta(minutes=15)]['high']=Decimal('1.02');self.assertEqual(signal(bars,t),'short')
  bars[t-timedelta(minutes=15)]['low']=Decimal('0.98');self.assertEqual(signal(bars,t),'none')
  del bars[t+timedelta(minutes=15)];self.assertEqual(signal(bars,t),'MISSING_BARS')
if __name__=='__main__':unittest.main()
