import unittest
from gap_reconciliation import utc_key

class GapTimezoneTests(unittest.TestCase):
    def test_unknown_timezone_is_not_assumed(self):
        with self.assertRaises(ValueError): utc_key('2020-12-24T22:30:00')
        self.assertEqual(utc_key('2020-12-24T22:30:00Z'),'2020-12-24T22:30:00+00:00')
        self.assertEqual(utc_key('2020-12-25T00:30:00+02:00'),'2020-12-24T22:30:00+00:00')

if __name__=='__main__': unittest.main()
