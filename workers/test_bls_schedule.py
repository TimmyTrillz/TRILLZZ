import json,unittest
from pathlib import Path
from bls_schedule_ingest import ingest

class BlsScheduleTests(unittest.TestCase):
    def test_employment_release_utc_and_dst(self):
        ingest(2021)
        root=Path(__file__).resolve().parents[1]
        events=json.loads((root/'data/calendar/official/bls-schedule-2021.json').read_text())['events']
        employment={e['timestamp_utc'] for e in events if e['event'].startswith('Employment Situation')}
        self.assertIn('2021-01-08T13:30:00Z',employment)
        self.assertIn('2021-07-02T12:30:00Z',employment)

if __name__=='__main__': unittest.main()
