import json,unittest
from pathlib import Path
import central_bank_crosscheck as cross

class CrosscheckTests(unittest.TestCase):
 def test_missing_and_mismatched_are_not_accepted(self):
  snapshot=cross.ROOT/'data/calendar/forex_factory_historical_2007_2025.json'
  original=cross.sha(snapshot);result=cross.run()
  self.assertEqual(cross.sha(snapshot),original)
  self.assertEqual(result['decision'],'PARTIAL_POLICY_CROSSCHECK_NEWS_GATE_BLOCKED')
  data=json.loads((cross.ROOT/'evidence/calendar-quality/central-bank-community-crosscheck.json').read_text(encoding='utf-8'))
  rba=next(x for x in data['comparisons'] if x['event']=='RBA Rate Statement' and x['expected_utc']=='2020-03-19T03:30:00Z')
  self.assertEqual(rba['decision'],'MISMATCH')
  self.assertTrue(all(x['decision']=='MISSING' for x in data['comparisons'] if not x['snapshot_times']))

if __name__=='__main__':unittest.main()
