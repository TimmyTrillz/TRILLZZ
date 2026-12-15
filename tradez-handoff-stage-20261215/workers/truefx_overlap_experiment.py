#!/usr/bin/env python3
"""Frozen cross-feed signal and timed-tick experiment; no orders or promotion."""
import csv,hashlib,io,json,zipfile
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path
import tick_execution
from failed_break_histdata_replay import independent
from netting_portfolio_replay import replay as account_replay
from truefx_independent_signal import signal as truefx_signal
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return h.hexdigest()
def dependency_hashes():
 return {name:sha(ROOT/'workers'/name) for name in ('truefx_overlap_experiment.py','truefx_independent_signal.py','tick_execution.py','failed_break_histdata_replay.py','netting_portfolio_replay.py','netting_account.py','netting_book.py','financing_stress.py')}
def validate(s):
 fixed={'candidate_id':'TRZ-TRUEFX-OVERLAP-FADE-2025-001','family':'four_bar_failed_break_fade_v1','symbol':'AUDUSD','development_month':'2025-12','entry_hour_utc':8,'prior_range_bars':4,'holding_bars':4,'pip_size':0.0001,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2,'max_tick_gap_seconds':60,'research_units_per_copy':1000,'research_account_copies':2};notes={'rules','rationale','failure_conditions'}
 if set(s)!=set(fixed)|notes or any(type(s[k])!=type(v) or s[k]!=v for k,v in fixed.items()) or any(not isinstance(s[k],str) or not s[k].strip() for k in notes):raise ValueError('unsupported frozen specification')
def ev_signal(bars,t):
 need=[t+timedelta(minutes=15*j) for j in range(-5,5)]
 if any(x not in bars for x in need):return 'MISSING_BARS'
 old=[bars[x] for x in need[:4]];trigger=bars[need[4]];high=max(x['high'] for x in old);low=min(x['low'] for x in old);up=trigger['high']>high and trigger['close']<high;down=trigger['low']<low and trigger['close']>low
 return 'short' if up and not down else 'long' if down and not up else 'none'
def run():
 spec=ROOT/'config/truefx_overlap_fade_2025_v1.json';s=json.loads(spec.read_text());validate(s);archive=ROOT/'data/truefx/inbox/AUDUSD-2025-12.zip';provenance=json.loads((ROOT/'evidence/truefx-data-ingest/AUDUSD_AUDUSD-2025-12.json').read_text());data=ROOT/'data/evtradelabs/canonical/AUDUSD_2025_M15.csv';evproof=json.loads((ROOT/'evidence/ev-canonical/AUDUSD_2025.json').read_text())
 if sha(archive)!=provenance['source_sha256'] or sha(data)!=evproof['canonical_sha256']:raise ValueError('source hash mismatch')
 ev={}
 with data.open(newline='',encoding='utf-8') as f:
  for row in csv.DictReader(f):
   t=datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00'))
   if t.year==2025 and t.month==12:ev[t]={'high':Decimal(row['bid_high']),'low':Decimal(row['bid_low']),'close':Decimal(row['bid_close'])}
 bars={};ticks_by_day={};previous=None;tick_count=0
 with zipfile.ZipFile(archive) as z:
  names=[n for n in z.namelist() if n.lower().endswith('.csv')]
  if len(names)!=1:raise ValueError('unexpected tick archive')
  with io.TextIOWrapper(z.open(names[0]),encoding='utf-8',newline='') as f:
   for row in csv.reader(f):
    if len(row)!=4 or row[0].strip().replace('/','')!='AUDUSD':raise ValueError('invalid tick symbol/schema')
    t=datetime.strptime(row[1].strip(),'%Y%m%d %H:%M:%S.%f').replace(tzinfo=timezone.utc);bid=Decimal(row[2]);ask=Decimal(row[3])
    if previous is not None and t<previous:raise ValueError('out-of-order ticks')
    if not bid.is_finite() or not ask.is_finite() or bid<=0 or ask<bid:raise ValueError('invalid quote')
    previous=t;key=t.replace(minute=t.minute//15*15,second=0,microsecond=0)
    if key not in bars:bars[key]={'high':bid,'low':bid,'close':bid}
    else:bars[key]['high']=max(bars[key]['high'],bid);bars[key]['low']=min(bars[key]['low'],bid);bars[key]['close']=bid
    if t.hour==8 or (t.hour==9 and t.minute==0 and t.second<=59):ticks_by_day.setdefault(t.date(),[]).append({'timestamp_utc':t.isoformat(),'symbol':'AUDUSD','bid':str(bid),'ask':str(ask)})
    tick_count+=1
 days=sorted(t for t in set(ev)|set(bars) if t.year==2025 and t.month==12 and t.weekday()<5 and t.hour==8 and t.minute==0);records=[]
 for t in days:
  a=ev_signal(ev,t);b=truefx_signal(bars,t);item={'entry_utc':t.isoformat(),'ev_signal':a,'truefx_signal':b,'signal_decision':'SIGNAL_MATCH' if a==b and a!='MISSING_BARS' else 'INSUFFICIENT_DATA' if 'MISSING_BARS' in (a,b) else 'SIGNAL_MISMATCH'}
  if item['signal_decision']=='SIGNAL_MATCH' and a in ('long','short'):
   ticks=ticks_by_day.get(t.date(),[]);end=t+timedelta(hours=1);order={'entry_utc':t.isoformat(),'deadline_utc':end.isoformat(),'side':a,'pip_size':0.0001,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2,'stop_pips':None,'target_pips':None,'max_gap_seconds':60}
   try:
    primary=tick_execution.simulate(ticks,order);other=independent(ticks,t,end,a);matching=all(primary[k]==other[k] for k in other);item['tick_decision']='REPLAY_MATCH' if matching else 'REPLAY_MISMATCH';item['tick_fill']=primary;item['independent_tick_fill']=other
    if matching:
     net=Decimal(primary['net_pips']);item['stress_net_pips']={'baseline':str(net),'extra_1_pip_spread':str(net-1),'double_slippage':str(net-Decimal('1.6')),'combined':str(net-Decimal('2.6'))}
     trade_ticks=[x for x in ticks if datetime.fromisoformat(primary['entry_utc'])<=datetime.fromisoformat(x['timestamp_utc'])<=datetime.fromisoformat(primary['exit_utc'])]
     orders=[]
     for copy in range(2):
      orders.extend([{'id':f'{copy}-entry','timestamp_utc':primary['entry_utc'],'symbol':'AUDUSD','side':'buy' if a=='long' else 'sell','units':'1000','fill':primary['entry'],'commission_usd':'0.12'},{'id':f'{copy}-exit','timestamp_utc':primary['exit_utc'],'symbol':'AUDUSD','side':'sell' if a=='long' else 'buy','units':'1000','fill':primary['exit'],'commission_usd':'0'}])
     config={'starting_balance_usd':5000,'max_quote_age_seconds':60,'daily_loss_limit_usd':100,'total_loss_limit_usd':250,'leverage':30,'max_open_positions':2,'reset_baseline':'balance'};key=t.date().isoformat();schedule={key:{'timestamp_utc':key+'T22:00:00Z','status':'closed','source':'synthetic; intraday research window only'}}
     try:
      risk=account_replay(trade_ticks,orders,config,schedule,{});item['shared_account_probe']={'decision':risk['decision'],'risk_checks':risk['risk_checks'],'breaches':risk['breaches'],'final_cash_usd':risk['final_cash_usd']}
     except ValueError as exc:item['shared_account_probe']={'decision':'BLOCKED','reason':str(exc)}
   except ValueError as exc:item['tick_decision']='BLOCKED';item['reason']=str(exc)
  records.append(item)
 matched=[x for x in records if x.get('tick_decision')=='REPLAY_MATCH'];total=sum((Decimal(x['tick_fill']['net_pips']) for x in matched),Decimal(0));account_blocked=sum(x.get('shared_account_probe',{}).get('decision')=='BLOCKED' for x in matched)
 stress={key:str(sum((Decimal(x['stress_net_pips'][key]) for x in matched),Decimal(0))) for key in ('baseline','extra_1_pip_spread','double_slippage','combined')}
 result={'candidate_id':s['candidate_id'],'decision':'NO_GO','state':'CROSS_SOURCE_DEVELOPMENT_ONLY','spec_sha256':sha(spec),'ev_data_sha256':sha(data),'truefx_archive_sha256':sha(archive),'engine_sha256':sha(Path(__file__)),'dependency_sha256':dependency_hashes(),'input_ticks':tick_count,'sessions':len(records),'signal_matches':sum(x['signal_decision']=='SIGNAL_MATCH' for x in records),'signal_mismatches':sum(x['signal_decision']=='SIGNAL_MISMATCH' for x in records),'insufficient_sessions':sum(x['signal_decision']=='INSUFFICIENT_DATA' for x in records),'matching_trade_windows':len(matched),'tick_blocked':sum(x.get('tick_decision')=='BLOCKED' for x in records),'tick_mismatches':sum(x.get('tick_decision')=='REPLAY_MISMATCH' for x in records),'net_pips_matched_windows':str(total),'stress_totals_pips':stress,'account_windows_blocked':account_blocked,'account_windows_with_breaches':sum(x.get('shared_account_probe',{}).get('decision')=='RISK_BREACH' for x in matched),'records':records,'limitations':['The local TrueFX file is user-supplied; source authenticity, full tick coverage and independence of liquidity lineage are not established.','TrueFX prices are indicative, not broker fills.','Matched-window P&L excludes disagreements, missing sessions and blocked windows; it is not the full strategy outcome.','Signal implementations are separate, but TrueFX bar aggregation is performed once, not independently reproduced.','Signals and fills are one month of development data, selected because it overlaps; no untouched validation.','Costs are hypothetical; no protective stop.','Account probe uses two identical copies per isolated window, synthetic limits and reset; it is not a full shared portfolio or funded-rule test.']}
 out=ROOT/'evidence/research-candidates/TRZ-TRUEFX-OVERLAP-FADE-2025-001';out.mkdir(parents=True,exist_ok=True);(out/'report.json').write_text(json.dumps(result,indent=2)+'\n');return {'decision':'NO_GO','sessions':len(records),'signal_matches':result['signal_matches'],'signal_mismatches':result['signal_mismatches'],'matched_trade_windows':len(matched),'tick_blocked':result['tick_blocked'],'net_pips_matched_windows':str(total),'account_windows_blocked':account_blocked}
if __name__=='__main__':print(json.dumps(run(),indent=2))
