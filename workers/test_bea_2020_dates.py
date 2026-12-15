import json,unittest
from pathlib import Path
from bea_2020_dates import ingest

class BeaDatesTests(unittest.TestCase):
 def test_dates_do_not_gain_unverified_utc_times(self):
  result=ingest();root=Path(__file__).resolve().parents[1]
  rows=json.loads((root/'data/calendar/official/bea-schedule-2020-dates.json').read_text())['events']
  self.assertEqual(len(rows),result['events'])
  self.assertTrue(all(r['timestamp_utc'] is None for r in rows))
  self.assertTrue(any(r['date']=='2020-11-25' and r['event'].startswith('Personal Income') and '10:00' in r['time_text'] for r in rows))
  self.assertTrue(any(r['date']=='2020-12-22' and 'Corporate Profits' in r['event'] for r in rows))

if __name__=='__main__': unittest.main()
