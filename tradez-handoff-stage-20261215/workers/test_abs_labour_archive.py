import json,unittest
from pathlib import Path
import abs_labour_archive,abs_release_anchors

class AbsLabourTests(unittest.TestCase):
 def test_complete_monthly_series_matches_individual_anchors(self):
  result=abs_labour_archive.run();self.assertEqual(result['failures'],[]);self.assertEqual(result['events'],24)
  abs_release_anchors.ingest();root=Path(__file__).resolve().parents[1]/'data/calendar/official'
  months=json.loads((root/'abs-labour-2020-2021.json').read_text())['events']
  anchors=json.loads((root/'abs-release-anchors.json').read_text())['events']
  indexed={row['reference_period']:row['timestamp_utc'] for row in months}
  for anchor in anchors:
   period=anchor['event'].removeprefix('Labour Force, Australia, ')
   self.assertEqual(indexed[period],anchor['timestamp_utc'])

if __name__=='__main__':unittest.main()
