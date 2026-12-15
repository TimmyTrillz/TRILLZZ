import unittest
from datetime import datetime,timedelta,timezone
import jpy_transfer_dev as transfer
import jpy_inside_dev as parent
import jpy_inside_independent as independent
from test_jpy_inside_dev import InsideFadeTests
class TransferTests(unittest.TestCase):
 def test_2016_signal_and_controls_independently_reproduced(self):
  rows=InsideFadeTests().rows();start=datetime(2016,1,4,7,15,tzinfo=timezone.utc)
  for i,row in enumerate(rows):row['timestamp_utc']=(start+timedelta(minutes=15*i)).isoformat()
  self.assertEqual(transfer.eligible(rows)[0],[(3,'short')]);ledger,controls=independent.simulate(rows,2016,42914);self.assertEqual(ledger,[parent.fill(rows,3,'short')]);self.assertEqual(len(controls),100)
if __name__=='__main__':unittest.main()
