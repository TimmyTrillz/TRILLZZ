#!/usr/bin/env python3
"""Event-driven research netting replay with explicit rollovers and risk checks."""
from collections import defaultdict
from datetime import datetime,time,timedelta,timezone
from decimal import Decimal
from netting_account import NettingAccount
from tick_execution import instant

def replay(ticks,orders,config,rollover_schedule,rates):
 if not ticks or not orders:raise ValueError('ticks and orders are required')
 mode=config.get('reset_baseline')
 if mode not in ('balance','equity'):raise ValueError('explicit reset baseline required')
 account=NettingAccount(config['starting_balance_usd'],config['max_quote_age_seconds'])
 risk_cfg={'initial_balance_usd':config['starting_balance_usd'],'daily_baseline_usd':config['starting_balance_usd'],'daily_loss_limit_usd':config['daily_loss_limit_usd'],'total_loss_limit_usd':config['total_loss_limit_usd'],'leverage':config['leverage'],'max_open_positions':config['max_open_positions']}
 events=defaultdict(lambda:{'ticks':[],'orders':[],'rollover':None,'reset':False});previous=None
 for t in ticks:
  when=instant(t['timestamp_utc'])
  if previous is not None and when<previous:raise ValueError('out-of-order ticks')
  previous=when;events[when]['ticks'].append(t)
 for order in orders:events[instant(order['timestamp_utc'])]['orders'].append(order)
 first=min(events);last=max(events);day=first.date()
 while day<=last.date():
  key=day.isoformat();rule=rollover_schedule.get(key)
  if not rule or not rule.get('source') or rule.get('status') not in ('charge','closed'):raise ValueError('missing explicit rollover schedule for '+key)
  boundary=instant(rule['timestamp_utc'])
  if boundary.date()!=day:raise ValueError('rollover date mismatch')
  if first<=boundary<=last:events[boundary]['rollover']=rule
  if 'reset_boundaries_utc' not in config:
   reset=datetime.combine(day,time.min,tzinfo=timezone.utc)
   if first<reset<=last:events[reset]['reset']=True
  day+=timedelta(days=1)
 if 'reset_boundaries_utc' in config:
  boundaries=config['reset_boundaries_utc']
  if not isinstance(boundaries,list):raise ValueError('reset boundaries must be an explicit list')
  parsed=[instant(item) for item in boundaries]
  if len(parsed)!=len(set(parsed)) or any(not first<item<=last for item in parsed):raise ValueError('duplicate or out-of-range reset boundary')
  for reset in parsed:events[reset]['reset']=True
 checks=0;breaches=[];rollovers=[];seen_orders=set()
 def check(now,phase):
  nonlocal checks
  result=account.risk(now,risk_cfg);checks+=1
  if result['breaches']:breaches.append({'timestamp_utc':now.isoformat(),'phase':phase,'rules':result['breaches'],'equity_usd':result['equity_usd']})
 for now,event in sorted(events.items()):
  # Check old marks first, so a new quote cannot hide a long gap in exposure.
  if account.book.positions:check(now,'before_quotes')
  updated=set()
  for tick in event['ticks']:
   symbol=tick['symbol']
   if symbol in updated:raise ValueError('duplicate symbol quote at same instant')
   updated.add(symbol);account.quote(symbol,tick['bid'],tick['ask'],now)
  check(now,'after_quotes')
  if event['rollover'] and account.book.positions:
   rule=event['rollover']
   if rule['status']=='charge':rollovers.append(account.rollover(now,rates))
   else:rollovers.append({'rollover_utc':now.isoformat(),'status':'closed_no_charge','source':rule['source']})
   check(now,'after_rollover')
  if event['reset']:
   risk_cfg['daily_baseline_usd']=str(account.cash if mode=='balance' else account.equity(now));check(now,'after_reset')
  for order in sorted(event['orders'],key=lambda x:x['id']):
   if order['id'] in seen_orders or order['symbol'] not in updated:raise ValueError('duplicate order or no exact execution quote')
   seen_orders.add(order['id']);account.execute(order['symbol'],order['side'],order['units'],order['fill'],order['commission_usd'],now);check(now,'after_order')
 if account.book.positions:raise ValueError('positions remain open at end of data')
 return {'decision':'RISK_BREACH' if breaches else 'RESEARCH_ONLY_NOT_FUNDED_RULE_VALIDATION','risk_checks':checks,'rollovers':rollovers,'breaches':breaches,'final_cash_usd':str(account.cash),'limitations':['Reset boundaries must be complete and separately verified against the selected account and historical server timezone; default UTC midnight is synthetic.','Rollover calendar, rates, commissions, execution and leverage are assumptions; FundedNext terms are not verified for this account.','Only direct or inverse USD conversion and average-cost netting are modelled.','Missing ticks, financing, conversion or open terminal positions fail closed.']}
