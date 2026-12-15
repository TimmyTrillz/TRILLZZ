import json,unittest
from pathlib import Path
import abs_retail_archive
class AbsRetailTests(unittest.TestCase):
 def test_cached_periods_and_verified_time(self):
  result=abs_retail_archive.run();self.assertEqual(result['failures'],[]);self.assertEqual(result['events'],24)
  path=Path(__file__).resolve().parents[1]/'data/calendar/official/abs-retail-2020-2021.json'
  rows=json.loads(path.read_text())['events'];march=next(x for x in rows if x['reference_period']=='March 2020')
  self.assertEqual(march['timestamp_utc'],'2020-05-06T01:30:00Z');self.assertEqual(len(march['source_sha256']),64)
if __name__=='__main__':unittest.main()
