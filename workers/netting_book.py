#!/usr/bin/env python3
"""Research-only average-cost FX netting book; commissions/conversion are external."""
from decimal import Decimal

class NettingBook:
 def __init__(self):self.positions={}
 def execute(self,symbol,side,units,price):
  if len(symbol)!=6 or not symbol.isalpha() or not symbol.isupper() or symbol[:3]==symbol[3:] or side not in ('buy','sell'):raise ValueError('invalid order')
  units=Decimal(str(units));price=Decimal(str(price))
  if not units.is_finite() or not price.is_finite() or units<=0 or price<=0:raise ValueError('invalid quantity or price')
  signed=units if side=='buy' else -units;old=self.positions.get(symbol,{'units':Decimal(0),'average':Decimal(0)})
  oldunits=old['units'];average=old['average'];realized=Decimal(0)
  if oldunits==0 or oldunits*signed>0:
   newunits=oldunits+signed;newavg=(abs(oldunits)*average+units*price)/abs(newunits)
  else:
   closed=min(abs(oldunits),units);realized=(price-average)*closed*(1 if oldunits>0 else -1)
   newunits=oldunits+signed
   newavg=Decimal(0) if newunits==0 else (price if oldunits*newunits<0 else average)
  if newunits:self.positions[symbol]={'units':newunits,'average':newavg}
  else:self.positions.pop(symbol,None)
  return {'symbol':symbol,'net_units':newunits,'average_price':newavg,'realized_quote_currency':realized,'quote_currency':symbol[3:]}
