import json,unittest
from pathlib import Path
import abs_macro_archive

class AbsMacroArchiveTests(unittest.TestCase):
 def test_cached_official_releases_and_dst(self):
  result=abs_macro_archive.run();self.assertEqual(result['failures'],[]);self.assertEqual(result['events'],16)
  path=Path(__file__).resolve().parents[1]/'data/calendar/official/abs-cpi-gdp-2020-2021.json'
  rows=json.loads(path.read_text())['events'];indexed={(x['category'],x['reference_period']):x for x in rows}
  self.assertEqual(indexed[('cpi','March 2020')]['timestamp_utc'],'2020-04-29T01:30:00Z')
  self.assertEqual(indexed[('cpi','September 2020')]['timestamp_utc'],'2020-10-28T00:30:00Z')
  self.assertTrue(all(len(x['source_sha256'])==64 for x in rows))

if __name__=='__main__':unittest.main()
