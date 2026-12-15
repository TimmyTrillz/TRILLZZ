import hashlib,json,unittest
from pathlib import Path
import calendar_repair_preview

class RepairPreviewTests(unittest.TestCase):
 def test_preview_preserves_snapshot_and_stays_blocked(self):
  root=Path(__file__).resolve().parents[1]
  source=root/'data/calendar/forex_factory_historical_2007_2025.json'
  before=hashlib.sha256(source.read_bytes()).hexdigest()
  result=calendar_repair_preview.run()
  after=hashlib.sha256(source.read_bytes()).hexdigest()
  self.assertEqual(before,after)
  self.assertEqual(result['decision'],'REPAIR_PREVIEW_ONLY_NEWS_GATE_BLOCKED')
  preview=json.loads((root/'evidence/calendar-quality/repair-preview.json').read_text())
  self.assertTrue(all(p['status']=='PROPOSED_SCHEDULE_TIME_NOT_APPLIED' for p in preview['proposals']))

if __name__=='__main__': unittest.main()
