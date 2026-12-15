#!/usr/bin/env python3
"""Explicit, per-date financing stress; no inferred swap or rollover schedule."""
from decimal import Decimal
from tick_execution import instant

def apply(positions,rollover_utc,rates,convert_to_usd):
 when=instant(rollover_utc);items=[];total=Decimal(0)
 for symbol,p in sorted(positions.items()):
  units=Decimal(str(p['units']))
  if not units.is_finite() or units==0:raise ValueError('invalid position units')
  side='long' if units>0 else 'short';key=(symbol,side,when.isoformat())
  if key not in rates:raise ValueError('missing explicit financing rate')
  rule=rates[key];rate=Decimal(str(rule['quote_per_unit']));multiplier=rule['multiplier']
  if not rate.is_finite() or type(multiplier) is not int or not 1<=multiplier<=7 or not rule.get('source'):raise ValueError('invalid financing evidence')
  quote_amount=abs(units)*rate*multiplier;usd=Decimal(str(convert_to_usd(quote_amount,symbol[3:],when)))
  if not usd.is_finite():raise ValueError('invalid conversion')
  total+=usd;items.append({'symbol':symbol,'side':side,'quote_amount':str(quote_amount),'currency':symbol[3:],'usd_amount':str(usd),'multiplier':multiplier,'source':rule['source']})
 return {'rollover_utc':when.isoformat(),'total_usd':str(total),'items':items,'decision':'RESEARCH_ONLY_NOT_BROKER_VERIFIED'}
