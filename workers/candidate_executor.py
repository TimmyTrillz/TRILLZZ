#!/usr/bin/env python3
"""Safely execute explicit, frozen, research-only one-bar candidate jobs."""
import hashlib, json, re, math
from datetime import datetime, timezone
from pathlib import Path
import independent_replay, research_engine, validation_evidence
ROOT=Path(__file__).resolve().parents[1]
QUEUE=ROOT/'queue'/'research-specs'
OUT=ROOT/'evidence'/'research-candidates'
def process():
 QUEUE.mkdir(parents=True,exist_ok=True); OUT.mkdir(parents=True,exist_ok=True); records=[]
 for source in sorted(QUEUE.glob('*.json')):
  cid=None; spec=None
  try:
   spec=json.loads(source.read_text(encoding='utf-8')); cid=spec['candidate_id']
   if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',cid): raise ValueError('invalid candidate ID')
   if spec.get('adapter') not in ('one_bar_direction_v1','four_bar_breakout_v1','four_bar_mean_reversion_v1','two_bar_reversal_v1','inside_bar_break_v1','four_bar_trend_v1','engulfing_close_v1','range_contraction_v1','two_bar_momentum_v1','previous_day_break_v1','wick_rejection_v1','two_bar_acceleration_v1') or spec.get('pair') not in ('AUDUSD','EURUSD','GBPUSD','USDJPY'): raise ValueError('unregistered adapter or pair')
   if spec.get('adapter')=='four_bar_mean_reversion_v1' and spec.get('direction')!='reversal': raise ValueError('mean reversion requires reversal direction')
   if spec.get('direction') not in ('continuation','reversal') or type(spec.get('entry_hour_utc')) is not int or not 0<=spec['entry_hour_utc']<=23: raise ValueError('invalid rules')
   if type(spec.get('is_year')) is not int or type(spec.get('oos_year')) is not int or not 2000<=spec['is_year']<spec['oos_year']<=2025: raise ValueError('invalid IS/OOS years')
   if float(spec['pip_size'])!=(0.01 if spec['pair']=='USDJPY' else 0.0001) or float(spec['commission_pips_round_trip'])<0 or float(spec['slippage_pips_each_fill'])<0: raise ValueError('invalid sizing or costs')
   holding=spec.get('max_hold_bars',1)
   if type(holding) is not int or holding not in (1,4,8,16):raise ValueError('invalid holding period')
   for key in ('stop_pips','target_pips'):
    val=spec.get(key)
    if val is not None and (type(val) not in (int,float) or not math.isfinite(val) or not 0<val<=500):raise ValueError('invalid exit threshold')
   digest=hashlib.sha256(source.read_bytes()).hexdigest(); dest=OUT/cid/digest; report=dest/'report.json'; replay=dest/'independent-replay.json'
   if not report.exists(): research_engine.run(source,dest)
   proof=independent_replay.replay(source,dest)
   validation=validation_evidence.evaluate(source,dest)
   state='RESEARCH_COMPLETE' if proof['decision']=='REPLAY_MATCH' else 'REPLAY_MISMATCH'
   records.append({'candidate_id':cid,'spec_sha256':digest,'state':state,'result':str(report.relative_to(ROOT)),'replay':str(replay.relative_to(ROOT)),'validation':str((dest/'validation-gates.json').relative_to(ROOT)),'promotion':validation['decision']})
  except (ValueError,KeyError,TypeError,OSError,json.JSONDecodeError) as err:
   reason=str(err);record={'source':source.name,'state':'BLOCKED','reason':reason}
   if isinstance(err,ValueError) and reason in ('missing bar during open position','missing exit bar for open position') and cid and re.fullmatch(r'[A-Za-z0-9_-]{1,80}',cid) and isinstance(spec,dict):
    try:
     digest=hashlib.sha256(source.read_bytes()).hexdigest();inputs={}
     for split in ('is','oos'):
      data=ROOT/'data'/'evtradelabs'/'canonical'/f"{spec['pair']}_{spec[split+'_year']}_M15.csv"
      inputs[split]=hashlib.sha256(data.read_bytes()).hexdigest()
     terminal=ROOT/'evidence'/'research-terminal'/cid/(digest+'.json');terminal.parent.mkdir(parents=True,exist_ok=True)
     terminal.write_text(json.dumps({'candidate_id':cid,'spec_sha256':digest,'input_sha256':inputs,'engine_sha256':hashlib.sha256((ROOT/'workers'/'research_engine.py').read_bytes()).hexdigest(),'decision':'BLOCKED_DATA_GAP','reason':reason,'promotion':'NO_GO'},indent=2)+'\n',encoding='utf-8')
     record.update({'candidate_id':cid,'terminal_evidence':str(terminal.relative_to(ROOT))})
    except (OSError,KeyError,TypeError):pass
   records.append(record)
 return records
