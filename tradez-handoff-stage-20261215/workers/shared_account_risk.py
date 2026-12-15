#!/usr/bin/env python3
"""Shared USD-quoted, one-symbol mark-to-market stress check; research only."""
from collections import defaultdict
from decimal import Decimal
from tick_execution import instant

def evaluate(ticks,trades,config):
    if not trades:raise ValueError('at least one trade is required')
    balance=Decimal(str(config['starting_balance_usd']));initial=balance
    daily=Decimal(str(config['daily_loss_limit_usd']));total=Decimal(str(config['total_loss_limit_usd']));max_open=config['max_open_positions']
    gap=config['max_quote_gap_seconds']
    if any(not x.is_finite() or x<=0 for x in (initial,daily,total)) or type(max_open) is not int or max_open<1 or type(gap) not in (int,float) or not 0<gap<=3600:raise ValueError('invalid risk assumptions')
    events=defaultdict(lambda:{'open':[],'close':[]});ids=set()
    for trade in trades:
        tid=trade['id'];start=instant(trade['entry_utc']);end=instant(trade['exit_utc']);units=Decimal(str(trade['units']));fee=Decimal(str(trade['commission_usd']))
        if tid in ids or end<=start or end.date()!=start.date() or trade['side'] not in ('long','short') or not units.is_finite() or units<=0 or not fee.is_finite() or fee<0:raise ValueError('invalid trade')
        ids.add(tid);events[start]['open'].append(trade);events[end]['close'].append(trade)
    positions={};seen=set();day=None;day_start=None;prev=None;breaches=[];min_equity=initial
    def check(now,equity):
        nonlocal min_equity
        min_equity=min(min_equity,equity)
        if day_start-equity>=daily:breaches.append({'time':now.isoformat(),'rule':'daily_loss'})
        if initial-equity>=total:breaches.append({'time':now.isoformat(),'rule':'total_loss'})
        if len(positions)>max_open:breaches.append({'time':now.isoformat(),'rule':'max_open_positions'})
    for tick in ticks:
        now=instant(tick['timestamp_utc']);bid=Decimal(str(tick['bid']));ask=Decimal(str(tick['ask']))
        if prev is not None and now<=prev:raise ValueError('ticks must be strictly ordered')
        if not bid.is_finite() or not ask.is_finite() or bid<=0 or ask<bid:raise ValueError('invalid quote')
        if positions and (now-prev).total_seconds()>gap:raise ValueError('quote gap during exposure')
        prev=now
        if day!=now.date():
            if positions:raise ValueError('overnight exposure requires rollover policy')
            day=now.date();day_start=balance
        def equity():
            return balance+sum((bid-p['entry'] if p['side']=='long' else p['entry']-ask)*p['units'] for p in positions.values())
        check(now,equity())
        event=events.get(now,{'open':[],'close':[]})
        for t in sorted(event['close'],key=lambda x:x['id']):
            if t['id'] not in positions:raise ValueError('close without position')
            p=positions.pop(t['id']);price=Decimal(str(t['exit_price']))
            if not price.is_finite() or price<=0 or (p['side']=='long' and price>bid) or (p['side']=='short' and price<ask):raise ValueError('invalid or favorable exit fill')
            balance+=(price-p['entry'] if p['side']=='long' else p['entry']-price)*p['units'];seen.add(('close',t['id']))
            check(now,equity())
        for t in sorted(event['open'],key=lambda x:x['id']):
            p={'side':t['side'],'entry':Decimal(str(t['entry_price'])),'units':Decimal(str(t['units']))}
            if not p['entry'].is_finite() or p['entry']<=0 or (p['side']=='long' and p['entry']<ask) or (p['side']=='short' and p['entry']>bid):raise ValueError('invalid or favorable entry fill')
            balance-=Decimal(str(t['commission_usd']));positions[t['id']]=p;seen.add(('open',t['id']));check(now,equity())
    if positions or len(seen)!=len(trades)*2:raise ValueError('missing event quote or unclosed position')
    return {'decision':'RISK_BREACH' if breaches else 'RESEARCH_ONLY_NOT_FUNDED_RULE_VALIDATION','final_balance_usd':str(balance),'minimum_equity_usd':str(min_equity),'breaches':breaches,'limitations':['One USD-quoted pair only; no margin, currency conversion, swap, or broker-specific netting.','UTC midnight is an assumption, not a verified provider reset.','Tick sequence and fills require independent source and broker review.']}
