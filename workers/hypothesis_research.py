#!/usr/bin/env python3
"""Proposal-only research queue. Model text is never executed as code."""
import hashlib,json,re
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FIELDS=('name','family','market_rationale','entry_rules','exit_rules','holding_period','risk_rules','failure_conditions','data_requirements')
def load(path):return json.loads(path.read_text(encoding='utf-8'))
def validate(value):
 if not isinstance(value,dict) or set(value)!=set(FIELDS):raise ValueError('proposal must contain exactly the required fields')
 for key in FIELDS:
  item=value[key]
  if not isinstance(item,str) or not 12<=len(item.strip())<=1600:raise ValueError(key+' must be a clear bounded text description')
 return value
def run(root=ROOT):
 pending=root/'queue/pending';done=root/'queue/completed';records=root/'evidence/hypotheses';capture=root/'evidence/controller';specs=root/'queue/research-specs'
 for p in (pending,done,records):p.mkdir(parents=True,exist_ok=True)
 for taskfile in sorted(done.glob('HYP-FX-*.json')):
  task=load(taskfile);key=task['task_id'];out=records/(key+'.json');rawfile=capture/(key+'-dispatch.json')
  if out.exists() or not rawfile.exists():continue
  try:
   raw=load(rawfile)
   if raw.get('decision')!='MODEL_RESPONSE_CAPTURED':continue
   text=''.join(x.get('text','') for x in raw.get('response',{}).get('content',[]) if x.get('type')=='text').strip()
   proposal=validate(json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',text,flags=re.I)))
   record={'candidate_id':key,'owner':'claude_code','proposal':proposal,'source_dispatch_sha256':hashlib.sha256(rawfile.read_bytes()).hexdigest(),'decision':'NO_GO','state':'BLOCKED_RULE_FORMALIZATION_AND_ADAPTER','reason':'Model prose is not a frozen machine-verifiable spec; no approved deterministic adapter or independent replay exists.','created_utc':datetime.now(timezone.utc).isoformat()}
  except (ValueError,TypeError,KeyError,json.JSONDecodeError) as exc:
   record={'candidate_id':key,'owner':'claude_code','decision':'NO_GO','state':'REJECTED_INVALID_PROPOSAL','reason':str(exc),'source_dispatch_sha256':hashlib.sha256(rawfile.read_bytes()).hexdigest(),'created_utc':datetime.now(timezone.utc).isoformat()}
  with out.open('x',encoding='utf-8') as f:json.dump(record,f,indent=2);f.write('\n')
 tasks=sorted(list(pending.glob('HYP-FX-*.json'))+list(done.glob('HYP-FX-*.json')))
 completed_count=len(list(specs.glob('STRUCT-FX-*.json')))
 active=any(p.parent==pending for p in tasks)
 waiting=any(p.parent==done and not (records/(p.stem+'.json')).exists() for p in tasks)
 last_count=max((load(p).get('structured_count_at_enqueue',0) for p in tasks),default=-5)
 if not active and not waiting and completed_count>=last_count+5:
  numbers=[int(m.group(1)) for p in tasks if (m:=re.fullmatch(r'HYP-FX-(\d+)\.json',p.name))];key=f'HYP-FX-{max(numbers,default=0)+1:04d}'
  analysis_path=root/'evidence/research-feedback/failure-analysis.json';feedback=[]
  if analysis_path.exists():
   groups=load(analysis_path).get('groups',[]);eligible=sorted((g for g in groups if g['trades']>=20),key=lambda x:x['net_pips_per_trade']);feedback=eligible[:3]+eligible[-3:]
  prior=[{'candidate_id':x.get('candidate_id'),'family':x.get('proposal',{}).get('family'),'state':x['state']} for x in (load(p) for p in sorted(records.glob('HYP-FX-*.json')))]
  prompt=('Return ONLY one JSON object with exactly these string fields: '+', '.join(FIELDS)+'. Propose a genuinely different AUDUSD M15 trading hypothesis; specify unambiguous completed-bar entry, time, exit, position sizing, costs and invalidation. No code, no promises, no broker orders. Explain market rationale and data needs. Previous hypothesis families: '+json.dumps(prior[-20:])+'. Exploratory development-year diagnostics only: '+json.dumps(feedback)+'. Do not use or optimize against 2021 results. The proposal is not executable until independently formalized and audited.')
  task={'task_id':key,'project':'Trading Strategy Discovery','worker':'claude_code','objective':prompt,'response_contract':'json','required_fields':list(FIELDS),'max_output_tokens':1000,'status':'pending','autorun':True,'requires_spend':False,'requires_live_action':False,'structured_count_at_enqueue':completed_count}
  try:
   with (pending/(key+'.json')).open('x',encoding='utf-8') as f:json.dump(task,f,indent=2);f.write('\n')
  except FileExistsError:pass
 board=[load(p) for p in sorted(records.glob('HYP-FX-*.json'))]
 for candidate in board:
  review=root/'evidence/hypothesis-reviews'/(candidate['candidate_id']+'.json')
  if review.exists():candidate['independent_review']=load(review)
 for taskfile in sorted(done.glob('HYP-REVIEW-FX-*.json')):
  key=taskfile.stem;dispatch=capture/(key+'-dispatch.json');reviewfile=root/'evidence/hypothesis-reviews'/(key+'.json')
  if not dispatch.exists():continue
  review=load(reviewfile) if reviewfile.exists() else None
  row={'candidate_id':key,'owner':'claude_code','state':review['state'] if review else 'BLOCKED_PENDING_INDEPENDENT_AUDIT','decision':'NO_GO','reason':'; '.join(review['decisive_reasons']) if review else 'Model correction captured; independent rule and risk audit is required.','evidence':'evidence/controller/'+key+'-dispatch.json','source_dispatch_sha256':hashlib.sha256(dispatch.read_bytes()).hexdigest()}
  if review:row['independent_review']=review
  board.append(row)
 formal=root/'evidence/research-candidates/HYP-FX-0001-FORMAL-V1';formal_report=formal/'report.json';formal_replay=formal/'independent-replay.json'
 if formal_report.exists() and formal_replay.exists():
  report=load(formal_report);proof=load(formal_replay);valid=proof.get('decision')=='REPLAY_MATCH' and all(proof.get(k)==report.get(k) for k in ('spec_sha256','data_sha256','ledger_sha256'))
  board.append({'candidate_id':report['candidate_id'],'owner':'codex','state':'DEVELOPMENT_RESEARCH_ONLY' if valid else 'BLOCKED_STALE_REPLAY','decision':'NO_GO','tested_dates':'2020 only','sample_size':report['trades'],'net_pips':report['net_pips'],'expectancy_pips':report['expectancy_pips'],'independent_replay':proof['decision'] if valid else 'STALE','reason':'No trades or profitable opportunity frequency in the 2020 development window; broker calibration, data completeness and untouched validation are missing.' if report['trades']==0 else 'Development result only; data completeness, broker calibration and untouched validation remain missing.','evidence':'evidence/research-candidates/HYP-FX-0001-FORMAL-V1/report.json'})
  if (formal/'filter-diagnostic.json').exists():board[-1]['filter_diagnostic']=load(formal/'filter-diagnostic.json')
 channel=root/'evidence/research-candidates/TRZ-CLOSE-CHANNEL-DEV-001'
 if (channel/'report.json').exists() and (channel/'independent-replay.json').exists():
  report=load(channel/'report.json');proof=load(channel/'independent-replay.json');valid=proof.get('decision')=='REPLAY_MATCH' and all(proof.get(k)==report.get(k) for k in ('spec_sha256','data_sha256','ledger_sha256')) and proof.get('report_sha256')==hashlib.sha256((channel/'report.json').read_bytes()).hexdigest()
  board.append({'candidate_id':report['candidate_id'],'owner':'codex','state':'DEVELOPMENT_RESEARCH_ONLY' if valid else 'BLOCKED_STALE_REPLAY','decision':'NO_GO','tested_dates':'2020 only','sample_size':report['trades'],'net_pips':report['net_pips'],'expectancy_pips':report['expectancy_pips'],'independent_replay':proof['decision'] if valid else 'STALE','random_controls_match':proof.get('controls_match') if valid else False,'controls_at_least_as_good':report['controls_at_least_as_good'],'reason':'Negative development expectancy; source gaps, broker costs and untouched validation remain unresolved.' if float(report['net_pips'])<=0 else 'Development result only; source gaps, broker costs and untouched validation remain unresolved.','evidence':'evidence/research-candidates/TRZ-CLOSE-CHANNEL-DEV-001/report.json'})
  if (channel/'cost-stress.json').exists():board[-1]['cost_stress']=load(channel/'cost-stress.json')
  if (channel/'loss-diagnostic.json').exists():board[-1]['loss_diagnostic']=load(channel/'loss-diagnostic.json')
 failed=root/'evidence/research-candidates/TRZ-FAILED-BREAK-DEV-001'
 if (failed/'report.json').exists() and (failed/'independent-replay.json').exists():
  report=load(failed/'report.json');proof=load(failed/'independent-replay.json');valid=proof.get('decision')=='REPLAY_MATCH' and all(proof.get(k)==report.get(k) for k in ('spec_sha256','data_sha256','ledger_sha256')) and proof.get('report_sha256')==hashlib.sha256((failed/'report.json').read_bytes()).hexdigest()
  board.append({'candidate_id':report['candidate_id'],'owner':'codex','state':'DEVELOPMENT_RESEARCH_ONLY' if valid else 'BLOCKED_STALE_REPLAY','decision':'NO_GO','tested_dates':'2020 only','sample_size':report['trades'],'net_pips':report['net_pips'],'expectancy_pips':report['expectancy_pips'],'independent_replay':proof['decision'] if valid else 'STALE','random_controls_match':proof.get('controls_match') if valid else False,'controls_at_least_as_good':report['controls_at_least_as_good'],'reason':'Negative development expectancy; missing broker calibration, full source coverage and untouched validation.' if float(report['net_pips'])<=0 else 'Development only; broker calibration, full source coverage and untouched validation remain missing.','evidence':'evidence/research-candidates/TRZ-FAILED-BREAK-DEV-001/report.json'})
  if (failed/'cost-stress.json').exists():board[-1]['cost_stress']=load(failed/'cost-stress.json')
  if (failed/'histdata-time-replay.json').exists():board[-1]['cross_source_tick_replay']=load(failed/'histdata-time-replay.json')
  if (failed/'histdata-signal-crosscheck.json').exists():board[-1]['cross_source_signal_check']=load(failed/'histdata-signal-crosscheck.json')
 jpy=root/'evidence/research-candidates/TRZ-JPY-INSIDE-FADE-DEV-001'
 if (jpy/'report.json').exists() and (jpy/'independent-replay.json').exists():
  report=load(jpy/'report.json');proof=load(jpy/'independent-replay.json');valid=proof.get('decision')=='REPLAY_MATCH' and all(proof.get(k)==report.get(k) for k in ('spec_sha256','data_sha256','ledger_sha256')) and proof.get('report_sha256')==hashlib.sha256((jpy/'report.json').read_bytes()).hexdigest()
  board.append({'candidate_id':report['candidate_id'],'owner':'codex','state':'DEVELOPMENT_RESEARCH_ONLY' if valid else 'BLOCKED_STALE_REPLAY','decision':'NO_GO','tested_dates':'2017 only','sample_size':report['trades'],'net_pips':report['net_pips'],'expectancy_pips':report['expectancy_pips'],'independent_replay':proof['decision'] if valid else 'STALE','random_controls_match':proof.get('controls_match') if valid else False,'controls_at_least_as_good':report['controls_at_least_as_good'],'reason':'Small development sample, stress sensitivity and missing independent data, broker calibration, news and untouched validation.','evidence':'evidence/research-candidates/TRZ-JPY-INSIDE-FADE-DEV-001/report.json'})
  if (jpy/'cost-stress.json').exists():board[-1]['cost_stress']=load(jpy/'cost-stress.json')
  if (jpy/'economics-diagnostic.json').exists():board[-1]['economics_diagnostic']=load(jpy/'economics-diagnostic.json')
 overlap=root/'evidence/research-candidates/TRZ-TRUEFX-OVERLAP-FADE-2025-001'/'report.json'
 if overlap.exists():
  report=load(overlap);board.append({'candidate_id':report['candidate_id'],'owner':'codex','state':'CROSS_SOURCE_DEVELOPMENT_ONLY','decision':'NO_GO','tested_dates':'2025-12 only','sample_size':report['matching_trade_windows'],'net_pips':report['net_pips_matched_windows'],'independent_replay':'Individual matched tick windows only','reason':'One-month exploratory overlap, one signal mismatch, costs and account assumptions unverified; no fresh validation.','evidence':'evidence/research-candidates/TRZ-TRUEFX-OVERLAP-FADE-2025-001/report.json','cost_stress':report['stress_totals_pips'],'signal_mismatches':report['signal_mismatches'],'insufficient_sessions':report['insufficient_sessions'],'account_windows_blocked':report['account_windows_blocked']})
  if (overlap.parent/'exception-diagnostic.json').exists():board[-1]['exception_diagnostic']='evidence/research-candidates/TRZ-TRUEFX-OVERLAP-FADE-2025-001/exception-diagnostic.json'
 multi=root/'evidence/research-candidates/TRZ-JPY-SESSION-FADE-MULTI-DEV-001'
 if (multi/'report.json').exists() and (multi/'independent-replay.json').exists():
  report=load(multi/'report.json');proof=load(multi/'independent-replay.json');valid=proof.get('decision')=='REPLAY_MATCH' and all(proof.get(k)==report.get(k) for k in ('spec_sha256','data_sha256','ledger_sha256')) and proof.get('report_sha256')==hashlib.sha256((multi/'report.json').read_bytes()).hexdigest()
  board.append({'candidate_id':report['candidate_id'],'owner':'codex','state':'MULTI_YEAR_DEVELOPMENT_ONLY' if valid else 'BLOCKED_STALE_REPLAY','decision':'NO_GO','tested_dates':'2017-2019 development only','sample_size':report['trades'],'eligible_sessions':report['eligible_sessions'],'net_pips':report['net_pips'],'expectancy_pips':report['expectancy_pips'],'independent_replay':proof['decision'] if valid else 'STALE','random_controls_match':all(x['controls_match'] for x in proof.get('years',{}).values()) if valid else False,'reason':'Negative multi-year development expectancy; broker costs, data completeness, news and untouched validation remain unresolved.' if float(report['net_pips'])<=0 else 'Development only; independent data, broker calibration and untouched validation remain unresolved.','evidence':'evidence/research-candidates/TRZ-JPY-SESSION-FADE-MULTI-DEV-001/report.json'})
  if (multi/'stress.json').exists():board[-1]['cost_stress']=load(multi/'stress.json')['cost_scenarios'];board[-1]['account_stress']='evidence/research-candidates/TRZ-JPY-SESSION-FADE-MULTI-DEV-001/stress.json'
 transfer=root/'evidence/research-candidates/TRZ-JPY-INSIDE-FADE-2016-DEV-001'
 if (transfer/'report.json').exists() and (transfer/'independent-replay.json').exists():
  report=load(transfer/'report.json');proof=load(transfer/'independent-replay.json');valid=proof.get('decision')=='REPLAY_MATCH' and all(proof.get(k)==report.get(k) for k in ('spec_sha256','data_sha256','ledger_sha256')) and proof.get('report_sha256')==hashlib.sha256((transfer/'report.json').read_bytes()).hexdigest()
  board.append({'candidate_id':report['candidate_id'],'owner':'codex','state':'EXPLORATORY_TRANSFER_ONLY' if valid else 'BLOCKED_STALE_REPLAY','decision':'NO_GO','tested_dates':'2016 only','sample_size':report['trades'],'net_pips':report['net_pips'],'expectancy_pips':report['expectancy_pips'],'independent_replay':proof['decision'] if valid else 'STALE','random_controls_match':proof.get('controls_match') if valid else False,'controls_at_least_as_good':report['controls_at_least_as_good'],'reason':'Negative exploratory transfer after selection; independent source, broker costs and untouched validation remain missing.' if float(report['net_pips'])<=0 else 'Exploratory transfer after selection; independent source, broker costs and untouched validation remain missing.','evidence':'evidence/research-candidates/TRZ-JPY-INSIDE-FADE-2016-DEV-001/report.json'})
  if (transfer/'cost-stress.json').exists():board[-1]['cost_stress']=load(transfer/'cost-stress.json')
 eur=root/'evidence/research-candidates/TRZ-EUR-MA-CROSS-DEV-001'
 if (eur/'report.json').exists() and (eur/'independent-replay.json').exists():
  report=load(eur/'report.json');proof=load(eur/'independent-replay.json');valid=proof.get('decision')=='REPLAY_MATCH' and all(proof.get(k)==report.get(k) for k in ('spec_sha256','data_sha256','ledger_sha256')) and proof.get('report_sha256')==hashlib.sha256((eur/'report.json').read_bytes()).hexdigest()
  board.append({'candidate_id':report['candidate_id'],'owner':'codex','state':'DEVELOPMENT_RESEARCH_ONLY' if valid else 'BLOCKED_STALE_REPLAY','decision':'NO_GO','tested_dates':'2019 only','sample_size':report['trades'],'net_pips':report['net_pips'],'expectancy_pips':report['expectancy_pips'],'independent_replay':proof['decision'] if valid else 'STALE','random_controls_match':proof.get('controls_match') if valid else False,'controls_at_least_as_good':report['controls_at_least_as_good'],'reason':'Negative development expectancy and small sample; independent data, broker calibration and untouched validation remain missing.' if float(report['net_pips'])<=0 else 'Development only; independent data, broker calibration and untouched validation remain missing.','evidence':'evidence/research-candidates/TRZ-EUR-MA-CROSS-DEV-001/report.json'})
  if (eur/'cost-stress.json').exists():board[-1]['cost_stress']=load(eur/'cost-stress.json')
  if (eur/'shared-bar-stress.json').exists():board[-1]['shared_bar_stress']=load(eur/'shared-bar-stress.json')
 gbp=root/'evidence/research-candidates/TRZ-GBP-PULLBACK-DEV-001'
 if (gbp/'report.json').exists() and (gbp/'independent-replay.json').exists():
  report=load(gbp/'report.json');proof=load(gbp/'independent-replay.json');valid=proof.get('decision')=='REPLAY_MATCH' and all(proof.get(k)==report.get(k) for k in ('spec_sha256','data_sha256','ledger_sha256')) and proof.get('report_sha256')==hashlib.sha256((gbp/'report.json').read_bytes()).hexdigest()
  board.append({'candidate_id':report['candidate_id'],'owner':'codex','state':'DEVELOPMENT_RESEARCH_ONLY' if valid else 'BLOCKED_STALE_REPLAY','decision':'NO_GO','tested_dates':'2018 only','sample_size':report['trades'],'net_pips':report['net_pips'],'expectancy_pips':report['expectancy_pips'],'independent_replay':proof['decision'] if valid else 'STALE','random_controls_match':proof.get('controls_match') if valid else False,'controls_at_least_as_good':report['controls_at_least_as_good'],'reason':'Negative development expectancy and small sample; independent data, broker calibration, news and untouched validation remain missing.' if float(report['net_pips'])<=0 else 'Development only; independent data, broker calibration and untouched validation remain missing.','evidence':'evidence/research-candidates/TRZ-GBP-PULLBACK-DEV-001/report.json'})
  if (gbp/'cost-stress.json').exists():board[-1]['cost_stress']=load(gbp/'cost-stress.json')
 rsi=root/'evidence/research-candidates/TRZ-RSI-REV-DEV-001';report_path=rsi/'report.json';replay_path=rsi/'independent-replay.json'
 if report_path.exists() and replay_path.exists():
  report=load(report_path);replay=load(replay_path)
  current=replay.get('decision')=='REPLAY_MATCH' and replay.get('spec_sha256')==report.get('spec_sha256') and replay.get('data_sha256')==report.get('data_sha256') and replay.get('ledger_sha256')==report.get('ledger_sha256')
  board.append({'candidate_id':report['candidate_id'],'owner':'codex','state':'DEVELOPMENT_RESEARCH_ONLY' if current else 'BLOCKED_STALE_REPLAY','decision':'NO_GO','tested_dates':'2020 only','sample_size':report['trades'],'net_pips':report['net_pips'],'expectancy_pips':report['expectancy_pips'],'controls_at_least_as_good':report['controls_at_least_as_good'],'control_count':len(report['control_totals_pips']),'independent_replay':replay['decision'] if current else 'STALE','reason':'Negative development expectancy; no untouched holdout, broker calibration, complete data or funded-account validation.' if float(report['net_pips'])<=0 else 'Research only; no untouched holdout, broker calibration, complete data or funded-account validation.','evidence':'evidence/research-candidates/TRZ-RSI-REV-DEV-001/report.json'})
  if (rsi/'independent-controls-audit.json').exists():board[-1]['random_controls_audit']=load(rsi/'independent-controls-audit.json')
  if (rsi/'cost-stress.json').exists():board[-1]['cost_stress']=load(rsi/'cost-stress.json')
 transfer0009=root/'evidence/research-candidates/STRUCT-FX-0009-TRANSFER-2015-2019'
 if (transfer0009/'report.json').exists() and (transfer0009/'independent-replay.json').exists():
  report=load(transfer0009/'report.json');proof=load(transfer0009/'independent-replay.json');h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
  try:valid=proof.get('decision')=='REPLAY_MATCH' and all(proof.get(k)==report.get(k) for k in ('spec_sha256','parent_spec_sha256','data_sha256','ledger_sha256')) and proof.get('report_sha256')==h(transfer0009/'report.json') and report['spec_sha256']==h(root/'config/struct_0009_transfer_2015_2019.json') and report['parent_spec_sha256']==h(root/'queue/research-specs/STRUCT-FX-0009.json') and report['engine_sha256']==h(root/'workers/struct_0009_transfer.py') and report['strategy_engine_sha256']==h(root/'workers/research_engine.py') and proof['replay_engine_sha256']==h(root/'workers/struct_0009_independent.py') and report['ledger_sha256']==h(transfer0009/'development-ledger.json') and all(d==h(root/'data/evtradelabs/canonical'/f'AUDUSD_{y}_M15.csv') for y,d in report['data_sha256'].items())
  except (OSError,KeyError,TypeError):valid=False
  try:valid=valid and all(d==h(root/'evidence/ev-canonical'/f'AUDUSD_{y}.json') for y,d in report['provenance_sha256'].items()) and len(report['provenance_sha256'])==5
  except (OSError,KeyError,TypeError):valid=False
  board.append({'candidate_id':report['candidate_id'],'owner':'codex','state':'EXPLORATORY_TRANSFER_ONLY' if valid else 'BLOCKED_STALE_REPLAY','decision':'NO_GO','tested_dates':'2015-2019 reused exploratory','sample_size':report['total']['trades'],'net_pips':report['total']['net_pips'],'expectancy_pips':report['total']['expectancy_pips'],'max_drawdown_pips':report['total']['max_drawdown_pips'],'trades_per_month':report['total']['trades_per_month_observed'],'independent_replay':proof['decision'] if valid else 'STALE','cost_stress':report['cost_stress_net_pips'],'reason':'Negative exploratory results in each tested year; broker costs, data completeness, source independence, account rules and a verifiably untouched holdout remain unresolved.','evidence':'evidence/research-candidates/STRUCT-FX-0009-TRANSFER-2015-2019/report.json','cross_source_tick_evidence':'evidence/research-feedback/priority-reviews/STRUCT-FX-0009-histdata.json'})
 boardfile=root/'evidence/research-feedback/hypothesis-board.json';boardfile.parent.mkdir(parents=True,exist_ok=True);boardfile.write_text(json.dumps({'decision':'RESEARCH_ONLY_NO_WINNERS','candidates':board},indent=2)+'\n',encoding='utf-8')
 return {'state':'RESEARCH_ONLY','recorded':len(board),'pending':len(list(pending.glob('HYP-FX-*.json'))),'last_structured_count':completed_count}
if __name__=='__main__':print(json.dumps(run(),indent=2))
