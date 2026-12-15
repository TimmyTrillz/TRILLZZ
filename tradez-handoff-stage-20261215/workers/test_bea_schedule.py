import json,unittest
from pathlib import Path
from bea_schedule_ingest import ingest

class BeaScheduleTests(unittest.TestCase):
    def test_default_and_exception_times(self):
        ingest()
        root=Path(__file__).resolve().parents[1]
        rows=json.loads((root/'data/calendar/official/bea-schedule-2021.json').read_text())['events']
        by_date={(r['date'],r['event']):r for r in rows}
        self.assertTrue(any(r['date']=='2021-01-28' and r['timestamp_utc']=='2021-01-28T13:30:00Z' for r in by_date.values()))
        self.assertTrue(any(r['date']=='2021-03-26' and r['event'].startswith('Gross Domestic Product by State') and r['timestamp_utc']=='2021-03-26T14:00:00Z' for r in by_date.values()))

if __name__=='__main__': unittest.main()
