import json,unittest
from pathlib import Path
import fed_statement_archive
class FedArchiveTests(unittest.TestCase):
 def test_ordinary_and_unscheduled_releases(self):
  result=fed_statement_archive.run();self.assertEqual(result['events'],18);self.assertEqual(result['failures'],[])
  root=Path(__file__).resolve().parents[1];data=json.loads((root/'data/calendar/official/fed-statements-2020-2021.json').read_text())
  rows={x['source'].rsplit('/',1)[-1]:x['timestamp_utc'] for x in data['events']}
  self.assertEqual(rows['monetary20200916a.htm'],'2020-09-16T18:00:00Z')
  self.assertEqual(rows['monetary20201216a.htm'],'2020-12-16T19:00:00Z')
  self.assertEqual(rows['monetary20200315a.htm'],'2020-03-15T21:00:00Z')
if __name__=='__main__':unittest.main()
