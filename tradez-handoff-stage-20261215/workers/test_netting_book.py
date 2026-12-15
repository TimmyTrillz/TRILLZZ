import unittest
from decimal import Decimal
from netting_book import NettingBook
class NettingTests(unittest.TestCase):
 def test_weighted_average_partial_close_reverse_and_flat(self):
  b=NettingBook();b.execute('EURUSD','buy',10000,'1.10');r=b.execute('EURUSD','buy',10000,'1.12');self.assertEqual(r['average_price'],Decimal('1.11'))
  r=b.execute('EURUSD','sell',5000,'1.13');self.assertEqual(r['realized_quote_currency'],Decimal('100.00'));self.assertEqual(r['net_units'],15000)
  r=b.execute('EURUSD','sell',20000,'1.09');self.assertEqual(r['realized_quote_currency'],Decimal('-300.00'));self.assertEqual(r['net_units'],-5000);self.assertEqual(r['average_price'],Decimal('1.09'))
  r=b.execute('EURUSD','buy',5000,'1.08');self.assertEqual(r['realized_quote_currency'],Decimal('50.00'));self.assertNotIn('EURUSD',b.positions)
 def test_rejects_bad_values(self):
  b=NettingBook()
  for quantity in (0,-1,'NaN'):
   with self.assertRaises(ValueError):b.execute('USDJPY','buy',quantity,150)
if __name__=='__main__':unittest.main()
