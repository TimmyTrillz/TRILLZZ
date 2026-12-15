#!/usr/bin/env python3
"""Schedule and import strictly bounded model proposals into research queue."""
import hashlib, json, re
import strategy_failure_analysis
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PENDING=ROOT/'queue'/'pending'; COMPLETED=ROOT/'queue'/'completed'; SPECS=ROOT/'queue'/'research-specs'
def load(p): return json.loads(p.read_text(encoding='utf-8'))
def research_feedback(specs,root=ROOT):
 """Aggregate replay-matched development results only; never supply evaluation-year metrics."""
 groups={}
 for spec in specs:
  try:
   path=root/'queue'/'research-specs'/(spec['candidate_id']+'.json')
   digest=hashlib.sha256(path.read_bytes()).hexdigest()
   dest=root/'evidence'/'research-candidates'/spec['candidate_id']/digest
   report=load(dest/'report.json');replay=load(dest/'independent-replay.json')
   if report.get('spec_sha256')!=digest or replay.get('spec_sha256')!=digest or replay.get('decision')!='REPLAY_MATCH':continue
   stats=report['results']['is'];n=stats['trades'];pnl=stats['net_pips']
   if type(n) is not int or n<0 or not isinstance(pnl,(int,float)):continue
   key=(spec['adapter'],spec['direction']);g=groups.setdefault(key,{'runs':0,'trades':0,'net_pips':0.0,'profitable_runs':0})
   g['runs']+=1;g['trades']+=n;g['net_pips']+=pnl;g['profitable_runs']+=int(pnl>0)
  except (OSError,KeyError,TypeError,ValueError):continue
 return [{'adapter':a,'direction':d,'runs':g['runs'],'trades':g['trades'],'net_pips':round(g['net_pips'],2),'profitable_runs':g['profitable_runs']} for (a,d),g in sorted(groups.items())]
def terminal_data_gap(spec):
 try:
  path=SPECS/(spec['candidate_id']+'.json');digest=hashlib.sha256(path.read_bytes()).hexdigest()
  proof=load(ROOT/'evidence'/'research-terminal'/spec['candidate_id']/(digest+'.json'))
  inputs={split:hashlib.sha256((ROOT/'data'/'evtradelabs'/'canonical'/f"{spec['pair']}_{spec[split+'_year']}_M15.csv").read_bytes()).hexdigest() for split in ('is','oos')}
  return proof.get('decision')=='BLOCKED_DATA_GAP' and proof.get('spec_sha256')==digest and proof.get('input_sha256')==inputs and proof.get('engine_sha256')==hashlib.sha256((ROOT/'workers'/'research_engine.py').read_bytes()).hexdigest()
 except (OSError,KeyError,TypeError,ValueError):return False
def run():
 SPECS.mkdir(parents=True,exist_ok=True)
 actions=[]
 for file in sorted(COMPLETED.glob('STRUCT-FX-*.json')):
  task=load(file); task_id=task['task_id']; capture=ROOT/'evidence'/'controller'/f'{task_id}-dispatch.json'; output=SPECS/f'{task_id}.json'; rejection=ROOT/'evidence'/'structured-rejections'/f'{task_id}.json'
  if output.exists() or rejection.exists() or not capture.exists(): continue
  try:
   record=load(capture)
   if record.get('decision')!='MODEL_RESPONSE_CAPTURED': continue
   raw=''.join(x.get('text','') for x in record.get('response',{}).get('content',[]) if x.get('type')=='text').strip()
   proposal=json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',raw,flags=re.I))
   if set(proposal)=={'direction','entry_hour_utc'}: proposal['adapter']='one_bar_direction_v1'
   if set(proposal)=={'adapter','direction','entry_hour_utc'}:proposal['max_hold_bars']=1
   if set(proposal)!={'adapter','direction','entry_hour_utc','max_hold_bars'} or proposal['adapter'] not in ('one_bar_direction_v1','four_bar_breakout_v1','four_bar_mean_reversion_v1','two_bar_reversal_v1','inside_bar_break_v1','four_bar_trend_v1','engulfing_close_v1','range_contraction_v1','two_bar_momentum_v1','previous_day_break_v1','wick_rejection_v1','two_bar_acceleration_v1') or proposal['direction'] not in ('continuation','reversal') or (proposal['adapter']=='four_bar_mean_reversion_v1' and proposal['direction']!='reversal') or type(proposal['entry_hour_utc']) is not int or not 0<=proposal['entry_hour_utc']<=23 or type(proposal['max_hold_bars']) is not int or proposal['max_hold_bars'] not in (1,4,8,16): raise ValueError('proposal is outside approved adapter schema')
   if any((load(p).get('adapter'),load(p).get('direction'),load(p).get('entry_hour_utc'),load(p).get('max_hold_bars',1))==(proposal['adapter'],proposal['direction'],proposal['entry_hour_utc'],proposal['max_hold_bars']) for p in SPECS.glob('STRUCT-FX-*.json')): raise ValueError('duplicate model proposal requires review')
   spec={'candidate_id':task_id,'adapter':proposal['adapter'],'purpose':'AI-proposed exploratory hypothesis; existing historical data may have been seen; never treated as preregistered','pair':'AUDUSD','entry_hour_utc':proposal['entry_hour_utc'],'direction':proposal['direction'],'is_year':2020,'oos_year':2021,'pip_size':0.0001,'commission_pips_round_trip':1.2,'slippage_pips_each_fill':0.8,'news_policy':'No news filter; exploratory research only','source_task':task_id,'created_utc':datetime.now(timezone.utc).isoformat()}
   if proposal['max_hold_bars']>1:spec.update({'max_hold_bars':proposal['max_hold_bars'],'stop_pips':12,'target_pips':24,'exit_policy':'Thresholds checked only on observed M15 bar opens; fills can gap beyond stop.'})
   with output.open('x',encoding='utf-8') as h: json.dump(spec,h,indent=2); h.write('\n')
   actions.append(task_id+': imported')
  except (ValueError,KeyError,TypeError,OSError) as error:
   rejection.parent.mkdir(parents=True,exist_ok=True)
   rejection.write_text(json.dumps({'task_id':task_id,'decision':'INVALID_PROPOSAL','reason':str(error),'timestamp':datetime.now(timezone.utc).isoformat()},indent=2)+'\n',encoding='utf-8')
   actions.append(task_id+': invalid proposal recorded: '+str(error))
 tasks=list(PENDING.glob('STRUCT-FX-*.json'))+list(COMPLETED.glob('STRUCT-FX-*.json'))
 active=any(load(p).get('status')=='pending' for p in PENDING.glob('STRUCT-FX-*.json'))
 prior=[load(p) for p in SPECS.glob('STRUCT-FX-*.json')]
 terminal=not tasks or all((SPECS/f'{load(p).get("task_id")}.json').exists() or (ROOT/'evidence'/'structured-rejections'/f'{load(p).get("task_id")}.json').exists() for p in tasks if p.parent==COMPLETED)
 done=all(any((ROOT/'evidence'/'research-candidates'/s['candidate_id']).glob('*/independent-replay.json')) or terminal_data_gap(s) for s in prior)
 if not active and terminal and done and len(prior)<2208:
  numbers=[int(m.group(1)) for p in tasks if (m:=re.fullmatch(r'STRUCT-FX-(\d+)\.json',p.name))]
  task_id=f'STRUCT-FX-{max(numbers,default=0)+1:04d}'
  used=sorted({(s['adapter'],s['direction'],s['entry_hour_utc'],s.get('max_hold_bars',1)) for s in prior})
  feedback=research_feedback(prior)
  diagnostics=strategy_failure_analysis.analyze(prior)['groups']
  eligible=sorted((x for x in diagnostics if x['trades']>=20),key=lambda x:x['net_pips_per_trade'])
  failure_examples=eligible[:3]+eligible[-3:]
  task={'task_id':task_id,'project':'Trading Strategy Discovery','worker':'claude_code','objective':f'Return ONLY JSON with exactly adapter, direction, entry_hour_utc, max_hold_bars. adapter is one_bar_direction_v1, four_bar_breakout_v1, four_bar_mean_reversion_v1, two_bar_reversal_v1, inside_bar_break_v1, four_bar_trend_v1, engulfing_close_v1, range_contraction_v1, two_bar_momentum_v1, previous_day_break_v1, wick_rejection_v1, or two_bar_acceleration_v1. direction is continuation or reversal (mean reversion must be reversal). entry_hour_utc is an integer 0-23. max_hold_bars is 1, 4, 8, or 16. Previously attempted combinations: {used}. Development-year replay-matched aggregated outcomes (net pips after assumed costs, not independent validation): {feedback}. Use outcomes as weak exploratory feedback, select a different combination and avoid claiming improvement. Rules use completed M15 bars and enter at the next open. For holds over one bar, exits check 12-pip stop and 24-pip target only at each subsequent bar open, or exit at maximum hold; gap fills may exceed the stop. No overnight positions. The evaluation year has been repeatedly reused and is contaminated; untouched future validation remains required. Exploratory research only; do not claim profitability.','response_contract':'json','required_fields':['adapter','direction','entry_hour_utc','max_hold_bars'],'max_output_tokens':250,'status':'pending','autorun':True,'requires_spend':False,'requires_live_action':False}
  task['objective']+=f' Development-only ledger examples with at least 20 trades, showing worst and best observed average outcomes: {failure_examples}. The net-plus-commission figure still includes spread and slippage. Treat all patterns as exploratory and avoid making a profitability claim.'
  PENDING.mkdir(parents=True,exist_ok=True)
  with (PENDING/f'{task_id}.json').open('x',encoding='utf-8') as h: json.dump(task,h,indent=2); h.write('\n')
  actions.append(task_id+': queued')
 return actions
