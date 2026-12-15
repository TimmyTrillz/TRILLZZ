import unittest
from calendar_quality import compare_anchor

class CalendarAnchorTests(unittest.TestCase):
    def test_conflicting_duplicate_cannot_hide_bad_time(self):
        anchor={'currency':'AUD','event':'Cash Rate','expected_utc':'2020-03-19T03:30:00Z'}
        good={'country':'AUD','event':'Cash Rate','timestamp_utc':'2020-03-19T03:30:00Z'}
        bad={**good,'timestamp_utc':'2020-03-18T20:30:00Z'}
        self.assertEqual(compare_anchor([good],anchor)['decision'],'MATCH')
        self.assertEqual(compare_anchor([good,bad],anchor)['decision'],'MISMATCH')
        self.assertEqual(compare_anchor([],anchor)['decision'],'MISMATCH')

if __name__=='__main__': unittest.main()
