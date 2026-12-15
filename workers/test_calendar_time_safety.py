import unittest
from calendar_ingest import parse_utc
class CalendarTimeSafetyTests(unittest.TestCase):
 def test_requires_explicit_timezone(self):
  with self.assertRaisesRegex(ValueError,'explicit timezone'):parse_utc('2020-03-19T14:30:00')
  self.assertEqual(parse_utc('2020-03-19T14:30:00+11:00').isoformat(),'2020-03-19T03:30:00+00:00')
if __name__=='__main__':unittest.main()
