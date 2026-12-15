#!/usr/bin/env python3
"""Research-only shared USD account with conservative direct FX conversions."""
from collections import defaultdict
from decimal import Decimal
from itertools import groupby
from tick_execution import instant

def audit(ticks,trades,config):
 if not trades:raise ValueError('at least one trade required')
 initial=Decimal(str(config['starting_balance_usd']));daily=Decimal(str(config['daily_loss_limit_usd']));total=Decimal(str(config['total_loss_limit_usd']));leverage=Decimal(str(config['leverage']));max_notional=Decimal(str(config['max_notional_usd']))
 max_positions=config['max_open_positions'];max_age=config['max_quote_age_seconds']
 if any(not x.is_finite() or x<=0 for x in (initial,daily,total,leverage,max_notional)) or type(max_positions) is not int or max_positions<1 or type(max_age) not in (int,float) or not 0<max_age<=3600:raise ValueError('invalid risk config')
 if config.get('account_mode')!='hedging' or config.get('reset_timezone')!='UTC':raise ValueError('unsupported account mode or reset')
 events=defaultdict(lambda:{'open':[],'close':[]});ids=set()
 for t in trades:
  symbol=t['symbol'];start=instant(t['entry_utc']);end=instant(t['exit_utc']);units=Decimal(str(t['units']));fee=Decimal(str(t['commission_usd']))
  if t['id'] in ids or len(symbol)!=6 or not symbol.isalpha() or not symbol.isupper() or symbol[:3]==symbol[3:] or end<=start or end.date()!=start.date() or t['side'] not in ('long','short') or not units.is_finite() or units<=0 or not fee.is_finite() or fee<0:raise ValueError('invalid trade or unsupported overnight exposure')
  ids.add(t['id']);events[start]['open'].append(t);events[end]['close'].append(t)
 balance=initial;day_start=initial;day=None;positions={};quotes={};seen=set();breaches=[];minimum=initial;previous=None
 def usd(amount,currency,now):
  if currency=='USD':return amount
  direct=currency+'USD';inverse='USD'+currency
  if direct in quotes:
   qt,bid,ask=quotes[direct]
   if (now-qt).total_seconds()>max_age:raise ValueError('stale conversion quote')
   return amount*(bid if amount>=0 else ask)
  if inverse in quotes:
   qt,bid,ask=quotes[inverse]
   if (now-qt).total_seconds()>max_age:raise ValueError('stale conversion quote')
   return amount/(ask if amount>=0 else bid)
  raise ValueError('missing conversion quote')
 def check(now):
  nonlocal minimum
  equity=balance;notional=Decimal(0)
  for p in positions.values():
   if p['symbol'] not in quotes:raise ValueError('missing position quote')
   qt,bid,ask=quotes[p['symbol']]
   if (now-qt).total_seconds()>max_age:raise ValueError('stale position quote')
   mark=bid if p['side']=='long' else ask
   quote=p['symbol'][3:];pnl=(mark-p['entry'] if p['side']=='long' else p['entry']-mark)*p['units']
   equity+=usd(pnl,quote,now);notional+=-usd(-mark*p['units'],quote,now)
  minimum=min(minimum,equity);rules=[]
  if day_start-equity>=daily:rules.append('daily_loss')
  if initial-equity>=total:rules.append('total_loss')
  if len(positions)>max_positions:rules.append('max_open_positions')
  if notional>max_notional:rules.append('max_notional')
  if equity<notional/leverage:rules.append('margin')
  breaches.extend({'time':now.isoformat(),'rule':r} for r in rules)
 for now,group in groupby(ticks,key=lambda x:instant(x['timestamp_utc'])):
  if previous is not None and now<=previous:raise ValueError('out-of-order quote groups')
  previous=now;updated=set()
  for tick in group:
   sym=tick['symbol'];bid=Decimal(str(tick['bid']));ask=Decimal(str(tick['ask']))
   if sym in updated or not bid.is_finite() or not ask.is_finite() or bid<=0 or ask<bid:raise ValueError('duplicate or invalid quote')
   updated.add(sym);quotes[sym]=(now,bid,ask)
  if day!=now.date():
   if positions:raise ValueError('overnight financing and reset not modelled')
   day=now.date();day_start=balance
  check(now);event=events.get(now,{'open':[],'close':[]})
  for t in sorted(event['close'],key=lambda x:x['id']):
   p=positions.get(t['id'])
   if p is None or p['symbol'] not in updated:raise ValueError('missing exact exit quote')
   _,bid,ask=quotes[p['symbol']];fill=Decimal(str(t['exit_price']))
   if not fill.is_finite() or fill<=0 or (p['side']=='long' and fill>bid) or (p['side']=='short' and fill<ask):raise ValueError('invalid exit fill')
   pnl=(fill-p['entry'] if p['side']=='long' else p['entry']-fill)*p['units']
   balance+=usd(pnl,p['symbol'][3:],now);del positions[t['id']];seen.add(('close',t['id']));check(now)
  for t in sorted(event['open'],key=lambda x:x['id']):
   sym=t['symbol']
   if sym not in updated:raise ValueError('missing exact entry quote')
   _,bid,ask=quotes[sym];fill=Decimal(str(t['entry_price']))
   if not fill.is_finite() or fill<=0 or (t['side']=='long' and fill<ask) or (t['side']=='short' and fill>bid):raise ValueError('invalid entry fill')
   positions[t['id']]={'symbol':sym,'side':t['side'],'units':Decimal(str(t['units'])),'entry':fill};balance-=Decimal(str(t['commission_usd']));seen.add(('open',t['id']));check(now)
 if positions or len(seen)!=2*len(trades):raise ValueError('missing exact event quote or open position')
 return {'decision':'RISK_BREACH' if breaches else 'RESEARCH_ONLY_NOT_FUNDED_RULE_VALIDATION','final_balance_usd':str(balance),'minimum_equity_usd':str(minimum),'breaches':breaches,'limitations':['Direct or inverse USD conversions only; no multi-hop conversion.','Hedging mode only; UTC reset, leverage and limits are assumptions.','Overnight financing and broker netting are not modelled.','Tick quote and fill provenance require independent review.']}
