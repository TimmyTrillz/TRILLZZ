#!/usr/bin/env python3
"""Independent event-driven Decimal replay; does not import strategy executor."""
import csv, hashlib, json
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def replay(spec_path,out):
 spec=json.loads(spec_path.read_text(encoding='utf-8')); report=json.loads((out/'report.json').read_text(encoding='utf-8'))
 if report['spec_sha256']!=sha(spec_path): raise ValueError('specification hash mismatch')
 result={}
 for split in ('is','oos'):
  data=ROOT/'data'/'evtradelabs'/'canonical'/f"{spec['pair']}_{spec[split+'_year']}_M15.csv"
  if sha(data)!=report['data_sha256'][split]: raise ValueError('input hash mismatch')
  expected=json.loads((out/f'{split}-ledger.json').read_text(encoding='utf-8')); actual=[]
  with data.open(newline='',encoding='utf-8') as h: rows=list(csv.DictReader(h))
  unit=Decimal(str(spec['pip_size']));slip=unit*Decimal(str(spec['slippage_pips_each_fill']));fee=Decimal(str(spec['commission_pips_round_trip']))
  holding=spec.get('max_hold_bars',1);stop=spec.get('stop_pips');target=spec.get('target_pips');last_exit=None
  if type(holding) is not int or not 1<=holding<=16: raise ValueError('invalid holding period')
  for idx in range(1,len(rows)-2):
   prev,entry,exitrow=rows[idx-1:idx+2]
   times=[datetime.fromisoformat(x['timestamp_utc'].replace('Z','+00:00')) for x in (prev,entry,exitrow)]
   if times[1].weekday()>4 or times[1].hour!=spec.get('entry_hour_utc',8) or times[1].minute!=0 or (times[1]-times[0]).total_seconds()!=900: continue
   if holding==1 and 'max_hold_bars' not in spec and (times[2]-times[1]).total_seconds()!=900:continue
   if holding>1 and (times[1]+timedelta(minutes=15*holding)).date()!=times[1].date():continue
   if last_exit is not None and times[1]<last_exit:continue
   diff=Decimal(prev['bid_close'])-Decimal(prev['bid_open'])
   if spec.get('adapter')=='wick_rejection_v1':
    op=Decimal(prev['bid_open']); close=Decimal(prev['bid_close']); high=Decimal(prev['bid_high']); low=Decimal(prev['bid_low']); span=high-low
    diff=Decimal(1) if span>0 and (min(op,close)-low)*Decimal(10)>span*Decimal(6) else Decimal(-1) if span>0 and (high-max(op,close))*Decimal(10)>span*Decimal(6) else Decimal(0)
   if spec.get('adapter')=='two_bar_acceleration_v1':
    if idx<2: continue
    old=rows[idx-2]; oldtime=datetime.fromisoformat(old['timestamp_utc'].replace('Z','+00:00'))
    if (times[0]-oldtime).total_seconds()!=900: continue
    first=Decimal(old['bid_close'])-Decimal(old['bid_open']); second=Decimal(prev['bid_close'])-Decimal(prev['bid_open'])
    diff=Decimal(1) if first>0 and second>first else Decimal(-1) if first<0 and second<first else Decimal(0)
   if spec.get('adapter')=='previous_day_break_v1':
    yesterday=times[1].date()-timedelta(days=1); prior=[]
    for row in rows[max(0,idx-192):idx]:
     if datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00')).date()==yesterday:prior.append(row)
    if len(prior)<80: continue
    ceiling=max(Decimal(row['bid_high']) for row in prior); floor=min(Decimal(row['bid_low']) for row in prior);last=Decimal(prev['bid_close'])
    diff=Decimal(1) if last>ceiling else Decimal(-1) if last<floor else Decimal(0)
   if spec.get('adapter')=='range_contraction_v1':
    if idx<2: continue
    older=rows[idx-2]; oldtime=datetime.fromisoformat(older['timestamp_utc'].replace('Z','+00:00'))
    if (times[0]-oldtime).total_seconds()!=900: continue
    oldrange=Decimal(older['bid_high'])-Decimal(older['bid_low']);newrange=Decimal(prev['bid_high'])-Decimal(prev['bid_low'])
    if oldrange<=0 or newrange>oldrange/Decimal(2): diff=Decimal(0)
   if spec.get('adapter') in ('two_bar_reversal_v1','inside_bar_break_v1','engulfing_close_v1','two_bar_momentum_v1'):
    if idx<2: continue
    earlier=rows[idx-2]; earlier_time=datetime.fromisoformat(earlier['timestamp_utc'].replace('Z','+00:00'))
    if (times[0]-earlier_time).total_seconds()!=900: continue
    old=Decimal(earlier['bid_close'])-Decimal(earlier['bid_open'])
    if spec['adapter']=='two_bar_reversal_v1': diff=Decimal(1) if old<0 and diff>0 else Decimal(-1) if old>0 and diff<0 else Decimal(0)
    elif spec['adapter']=='two_bar_momentum_v1': diff=Decimal(1) if old>0 and diff>0 else Decimal(-1) if old<0 and diff<0 else Decimal(0)
    elif spec['adapter']=='engulfing_close_v1': diff=Decimal(1) if old<0 and diff>0 and Decimal(prev['bid_close'])>Decimal(earlier['bid_high']) else Decimal(-1) if old>0 and diff<0 and Decimal(prev['bid_close'])<Decimal(earlier['bid_low']) else Decimal(0)
    else:
     if idx<3: continue
     mother,inside,trigger=rows[idx-3:idx]
     dates=[datetime.fromisoformat(x['timestamp_utc'].replace('Z','+00:00')) for x in (mother,inside,trigger)]
     if any((dates[j+1]-dates[j]).total_seconds()!=900 for j in (0,1)): continue
     contained=Decimal(inside['bid_high'])<Decimal(mother['bid_high']) and Decimal(inside['bid_low'])>Decimal(mother['bid_low'])
     close=Decimal(trigger['bid_close']);diff=(Decimal(1) if close>Decimal(inside['bid_high']) else Decimal(-1) if close<Decimal(inside['bid_low']) else Decimal(0)) if contained else Decimal(0)
   if spec.get('adapter') in ('four_bar_breakout_v1','four_bar_mean_reversion_v1','four_bar_trend_v1'):
    if idx<5: continue
    history=rows[idx-5:idx]
    dates=[datetime.fromisoformat(x['timestamp_utc'].replace('Z','+00:00')) for x in history]
    if any((dates[j+1]-dates[j]).total_seconds()!=900 for j in range(4)): continue
    price=Decimal(prev['bid_close']); ceiling=max(Decimal(x['bid_high']) for x in history[:4]); floor=min(Decimal(x['bid_low']) for x in history[:4])
    if spec['adapter']=='four_bar_breakout_v1': diff=Decimal(1) if price>ceiling else Decimal(-1) if price<floor else Decimal(0)
    elif spec['adapter']=='four_bar_mean_reversion_v1':
     mean=sum(Decimal(x['bid_close']) for x in history[:4])/Decimal(4)
     diff=Decimal(1) if price>mean else Decimal(-1) if price<mean else Decimal(0)
    else:
     moves=[Decimal(x['bid_close'])-Decimal(x['bid_open']) for x in history[1:]]
     diff=Decimal(1) if all(x>0 for x in moves) else Decimal(-1) if all(x<0 for x in moves) else Decimal(0)
   if diff==0: continue
   long=(diff>0)==(spec.get('direction','continuation')=='continuation')
   buy=Decimal(entry['ask_open' if long else 'bid_open'])+(slip if long else -slip)
   reason='time_exit';chosen=None
   for step in range(1,holding+1):
    if idx+step>=len(rows):raise ValueError('missing exit bar for open position')
    obs=rows[idx+step];when=datetime.fromisoformat(obs['timestamp_utc'].replace('Z','+00:00'))
    if when!=times[1]+timedelta(minutes=15*step):raise ValueError('missing bar during open position')
    mark=Decimal(obs['bid_open' if long else 'ask_open']);move=(mark-buy)/unit*(1 if long else -1)
    if stop is not None and move<=-Decimal(str(stop)):reason='stop_at_open';chosen=obs;break
    if target is not None and move>=Decimal(str(target)):reason='target_at_open';chosen=obs;break
    if step==holding:chosen=obs
   exitrow=chosen;last_exit=datetime.fromisoformat(exitrow['timestamp_utc'].replace('Z','+00:00'))
   sell=Decimal(exitrow['bid_open' if long else 'ask_open'])+(-slip if long else slip)
   net=(sell-buy)/unit*(1 if long else -1)-fee
   trade={'entry_utc':entry['timestamp_utc'],'exit_utc':exitrow['timestamp_utc'],'side':'long' if long else 'short','entry':float(buy),'exit':float(sell),'net_pips':float(net)}
   if 'max_hold_bars' in spec or stop is not None or target is not None:trade['exit_reason']=reason
   actual.append(trade)
  mismatch=[]
  if len(actual)!=len(expected): mismatch.append(f'trade count differs: {len(actual)} versus {len(expected)}')
  for i,(a,b) in enumerate(zip(actual,expected)):
   if any(a[k]!=b[k] for k in ('entry_utc','exit_utc','side')) or a.get('exit_reason')!=b.get('exit_reason') or any(abs(a[k]-b[k])>1e-7 for k in ('entry','exit','net_pips')): mismatch.append(f'trade {i+1} differs');break
  result[split]={'decision':'MATCH' if not mismatch else 'MISMATCH','trades':len(actual),'mismatches':mismatch}
 result_record={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'REPLAY_MATCH' if all(x['decision']=='MATCH' for x in result.values()) else 'REPLAY_MISMATCH','spec_sha256':sha(spec_path),'replay_engine_sha256':sha(Path(__file__)),'results':result,'limitations':['Separate implementation but same data and development environment; not a third-party audit.','A matching replay is not evidence of profitability.']}
 (out/'independent-replay.json').write_text(json.dumps(result_record,indent=2)+'\n',encoding='utf-8');return result_record
if __name__=='__main__': print(json.dumps(replay(ROOT/'config'/'research_baseline_v1.json',ROOT/'evidence'/'research-baseline'),indent=2))
