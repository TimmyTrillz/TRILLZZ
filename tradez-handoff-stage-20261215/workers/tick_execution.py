#!/usr/bin/env python3
"""Research-only single-position executable quote simulation; no broker access."""
from datetime import datetime,timezone
from decimal import Decimal

def instant(value):
    d=datetime.fromisoformat(value.replace('Z','+00:00')) if isinstance(value,str) else value
    if d.tzinfo is None:raise ValueError('timestamp must have timezone')
    return d.astimezone(timezone.utc)

def simulate(ticks,order):
    start=instant(order['entry_utc']); deadline=instant(order['deadline_utc'])
    if deadline<=start or deadline.date()!=start.date():raise ValueError('invalid or overnight window')
    side=order['side'];unit=Decimal(str(order['pip_size']));slip=Decimal(str(order['slippage_pips_each_fill']))*unit
    fee=Decimal(str(order['commission_pips_round_trip']));max_gap=order['max_gap_seconds']
    if side not in ('long','short') or not unit.is_finite() or unit<=0 or not slip.is_finite() or slip<0 or not fee.is_finite() or fee<0 or type(max_gap) not in (int,float) or not 0<max_gap<=3600:raise ValueError('invalid assumptions')
    stop=Decimal(str(order['stop_pips'])) if order.get('stop_pips') is not None else None
    target=Decimal(str(order['target_pips'])) if order.get('target_pips') is not None else None
    if any(x is not None and (not x.is_finite() or x<=0) for x in (stop,target)):raise ValueError('invalid thresholds')
    entry=None;previous=None;last_seen=None
    for tick in ticks:
        now=instant(tick['timestamp_utc']);bid=Decimal(str(tick['bid']));ask=Decimal(str(tick['ask']))
        if last_seen is not None and now<last_seen:raise ValueError('out-of-order quotes')
        last_seen=now
        if not bid.is_finite() or not ask.is_finite() or bid<=0 or ask<bid:raise ValueError('invalid bid/ask')
        if now<start:continue
        if entry is None:
            if now>deadline or (now-start).total_seconds()>max_gap:raise ValueError('no timely entry quote')
            entry=ask+slip if side=='long' else bid-slip;previous=now;entry_time=now
        elif (now-previous).total_seconds()>max_gap:raise ValueError('quote gap during open position')
        previous=now;mark=bid if side=='long' else ask;move=(mark-entry)/unit*(1 if side=='long' else -1)
        reason='stop' if stop is not None and move<=-stop else 'target' if target is not None and move>=target else 'time' if now>=deadline else None
        if reason:
            exit_price=mark-slip if side=='long' else mark+slip
            net=(exit_price-entry)/unit*(1 if side=='long' else -1)-fee
            return {'entry_utc':entry_time.isoformat(),'exit_utc':now.isoformat(),'side':side,'entry':str(entry),'exit':str(exit_price),'exit_reason':reason,'net_pips':str(net),'decision':'RESEARCH_ONLY'}
    raise ValueError('missing timely exit quote')
