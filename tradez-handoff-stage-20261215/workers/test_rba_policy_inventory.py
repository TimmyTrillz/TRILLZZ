import json
import unittest
from pathlib import Path
import rba_decision_archive

class PolicyInventoryTests(unittest.TestCase):
 def test_official_inventory_and_sydney_daylight_saving(self):
  result=rba_decision_archive.compile_policy_inventory()
  self.assertEqual(result['events'],23)
  path=Path(__file__).resolve().parents[1]/'data/calendar/official/rba-policy-inventory-2020-2021.json'
  data=json.loads(path.read_text(encoding='utf-8'))
  events={item['date_sydney']:item for item in data['events']}
  self.assertEqual(events['2020-03-19']['timestamp_utc'],'2020-03-19T03:30:00Z')
  self.assertEqual(events['2020-07-07']['timestamp_utc'],'2020-07-07T04:30:00Z')
  self.assertIn('NOT_COMPLETE',data['decision'])

if __name__=='__main__':unittest.main()
