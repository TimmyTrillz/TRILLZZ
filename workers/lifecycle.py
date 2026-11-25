#!/usr/bin/env python3
"""Generic bounded research lifecycle: task -> artifact -> review -> next route.

It never promotes a result, spends money, accesses a broker, or alters legacy
queue entries. Only lifecycle-tagged routes (and explicitly adopted IDs) flow.
"""
from __future__ import annotations
import json,re
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]; PENDING=ROOT/'queue'/'pending'; COMPLETED=ROOT/'queue'/'completed'
CONFIG=json.loads((ROOT/'config'/'lifecycle.json').read_text(encoding='utf-8'))
def load(p:Path)->dict:return json.loads(p.read_text(encoding='utf-8'))
def write(p:Path,v:dict)->None:p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2)+'\n',encoding='utf-8')
def exists(task_id:str)->bool:return any(task_id==load(p).get('task_id') for p in list(PENDING.glob('*.json'))+list(COMPLETED.glob('*.json')))
def audit_exists_for(task_id:str)->bool:
 return any(task_id in str(load(p).get('task_id','')) and load(p).get('local_action')=='logic_audit' for p in list(PENDING.glob('*.json'))+list(COMPLETED.glob('*.json')))
def model_text(record:dict)->str:return ''.join(x.get('text','') for x in record.get('response',{}).get('content',[]) if x.get('type')=='text').strip()
def verdict(text:str)->str:
 match=re.search(r'decision:\s*`?([a-z_ -]+)',text,re.I); fallback=re.search(r'\b(blocked|no-go|rejected|continue)\b',text,re.I)
 return match.group(1).strip().lower() if match else fallback.group(1).lower() if fallback else ''
def candidate(record:dict)->dict|None:
 raw=re.sub(r'^```json\s*|\s*```$','',model_text(record),flags=re.I).strip()
 try:return json.loads(raw)
 except json.JSONDecodeError:return None
def adopted(task:dict)->bool:return task.get('lifecycle') is True or task.get('task_id') in CONFIG['adopt_task_ids']
def pending_model_routes()->int:
 return sum(1 for p in PENDING.glob('*.json') if p.name!='README.md' and (lambda t:t.get('lifecycle') is True and t.get('worker')=='claude_code' and t.get('autorun') is True)(load(p)))
def active_slots()->int:
 pending=pending_model_routes(); waiting=0
 for p in (ROOT/'evidence'/'discovery').glob('DISC-AUTO-*-result-v*.json'):
  task_id=p.name.split('-result')[0]; review=ROOT/'evidence'/'controller'/'review'/f'{task_id}-review.json'
  if not review.exists() or load(review).get('decision')!='REVIEW_CAPTURED':waiting+=1
 return pending+waiting
def unresolved_candidates()->int:
 """Rejected routes are preserved, but no longer consume future research capacity."""
 total=0
 for result in (ROOT/'evidence'/'discovery').glob('DISC-AUTO-*-result-v*.json'):
  task_id=result.name.split('-result')[0]
  review=ROOT/'evidence'/'controller'/'review'/f'{task_id}-review.json'
  if review.exists() and verdict(model_text(load(review))) in {'blocked','no-go','rejected'}:
   continue
  total+=1
 return total
def main()->int:
 made=[]; evidence=ROOT/'evidence'/'controller'
 # Materialise structured candidate evidence for any completed lifecycle research task.
 for task_file in COMPLETED.glob('*.json'):
  task=load(task_file)
  if not adopted(task) or task.get('worker')!='claude_code':continue
  task_id=task.get('task_id'); dispatch=evidence/f'{task_id}-dispatch.json'; result=ROOT/'evidence'/'discovery'/f'{task_id}-result-v1.json'
  if dispatch.exists() and not result.exists():
   record=load(dispatch); spec=candidate(record)
   if record.get('decision')=='MODEL_RESPONSE_CAPTURED' and spec:
    write(result,{'task_id':task_id,'project':task.get('project'),'summary':'Frozen hypothesis only; no performance claim or promotion.','candidate':spec,'claims':[],'evidence_paths':[str(dispatch.relative_to(ROOT))],'tests_run':['structured response validation'],'blockers':['Independent review and data provenance are required before any backtest.'],'requires_spend':False,'requires_live_action':False});made.append(f'{task_id}:result')
  if result.exists() and not exists(f'REVIEW-{task_id}'):
   review={'task_id':f'REVIEW-{task_id}','project':'Trading Audit Summary','worker':'reviewer','review_source':str(result.relative_to(ROOT)),'objective':'Independent evidence review only; never approve a strategy solely from a specification.','status':'pending','autorun':True,'lifecycle':True,'requires_spend':False,'requires_live_action':False}
   write(PENDING/f'REVIEW-{task_id}.json',review);made.append(f'{task_id}:review')
 # Every captured review receives an append-only decision record through a local task.
 for review in (evidence/'review').glob('*-review.json') if (evidence/'review').exists() else []:
  rec=load(review); source=rec.get('source_result',''); task_id=Path(source).name.split('-result')[0]
  result=ROOT/source
  if (task_id in CONFIG['adopt_task_ids'] or task_id.startswith('DISC-AUTO-')) and rec.get('decision')=='REVIEW_CAPTURED' and result.exists() and not exists(f'DECISION-{task_id}'):
   task={'task_id':f'DECISION-{task_id}','project':'Trading Audit Summary','worker':'windows_local','local_action':'decision_ledger','review_source':str(review.relative_to(ROOT)),'candidate_source':source,'objective':'Persist the reviewer outcome with hashes; no strategy promotion.','status':'pending','autorun':True,'lifecycle':True,'requires_spend':False,'requires_live_action':False}
   write(PENDING/f'DECISION-{task_id}.json',task);made.append(f'{task_id}:decision-ledger')
 # A captured BLOCKED/NO-GO review seeds exactly one distinct next research route.
 reviews=sorted((evidence/'review').glob('*-review.json')) if (evidence/'review').exists() else []
 has_terminal=False
 for review in reviews:
  rec=load(review); source=rec.get('source_result',''); task_id=Path(source).name.split('-result')[0]
  if task_id not in CONFIG['adopt_task_ids'] and not task_id.startswith('DISC-AUTO-'):continue
  text=model_text(rec); outcome=verdict(text)
  if rec.get('decision')=='REVIEW_CAPTURED' and outcome in {'blocked','no-go','rejected'}:has_terminal=True
  if rec.get('decision')=='REVIEW_CAPTURED' and outcome=='continue' and not audit_exists_for(task_id):
   source=rec.get('source_result')
   audit={'task_id':f'AUDIT-{task_id}','project':'Trading Audit Summary','worker':'windows_local','local_action':'logic_audit','review_source':source,'objective':'Deterministic bid/ask, cost-model and look-ahead audit before data onboarding or backtest.','status':'pending','autorun':True,'lifecycle':True,'requires_spend':False,'requires_live_action':False}
   write(PENDING/f'AUDIT-{task_id}.json',audit);made.append(f'{task_id}:logic-audit')
 # A passed logic audit creates a local data-contract validation, not a backtest.
 for audit in (ROOT/'evidence'/'audits').glob('AUDIT-DISC-*.json'):
  task_id=audit.stem.removeprefix('AUDIT-'); result=ROOT/'evidence'/'discovery'/f'{task_id}-result-v1.json'
  if load(audit).get('gate')=='PASS' and result.exists() and not exists(f'DATA-{task_id}'):
   task={'task_id':f'DATA-{task_id}','project':'Project Status Audit','worker':'windows_local','local_action':'data_contract','candidate_source':str(result.relative_to(ROOT)),'objective':'Validate bid/ask, UTC and OOS requirements. This is not data acquisition or a backtest.','status':'pending','autorun':True,'lifecycle':True,'requires_spend':False,'requires_live_action':False}
   write(PENDING/f'DATA-{task_id}.json',task);made.append(f'{task_id}:data-contract')
 # A successful data contract unlocks a code-review contract, still not execution.
 for contract in (ROOT/'evidence'/'data-contracts').glob('DISC-*.json'):
  task_id=contract.stem; result=ROOT/'evidence'/'discovery'/f'{task_id}-result-v1.json'
  if load(contract).get('decision')=='DATA_CONTRACT_READY' and result.exists() and not exists(f'ADAPTER-{task_id}'):
   task={'task_id':f'ADAPTER-{task_id}','project':'Backtest Engineering','worker':'windows_local','local_action':'adapter_contract','candidate_source':str(result.relative_to(ROOT)),'objective':'Create a versioned implementation contract; do not execute a strategy or MT5.','status':'pending','autorun':True,'lifecycle':True,'requires_spend':False,'requires_live_action':False}
   write(PENDING/f'ADAPTER-{task_id}.json',task);made.append(f'{task_id}:adapter-contract')
 unvalidated_count=unresolved_candidates()
 # Release existing, mechanically distinct deferred work as soon as capacity opens.
 # Data rotation for one candidate must never freeze unrelated discovery.
 released=[]; scheduled_families=set()
 completed_families={load(p).get('family') for p in COMPLETED.glob('*.json') if load(p).get('lifecycle')}
 if has_terminal and unvalidated_count<CONFIG['max_unvalidated_hypotheses']:
  capacity=min(CONFIG['max_active_model_research']-active_slots(),CONFIG['max_unvalidated_hypotheses']-unvalidated_count)
  for task_file in sorted(PENDING.glob('DISC-AUTO-FX-*.json')):
   task=load(task_file)
   if capacity<=0: break
   if task.get('status')!='deferred' or task.get('worker')!='claude_code' or not task.get('lifecycle'): continue
   family=task.get('family','')
   if family in scheduled_families or family in completed_families: continue
   task.update({'status':'pending','autorun':True})
   task.pop('deferred_reason',None)
   write(task_file,task); scheduled_families.add(family); released.append(task.get('task_id')); capacity-=1
   unvalidated_count+=1
 if has_terminal and active_slots()<CONFIG['max_active_model_research'] and unvalidated_count<CONFIG['max_unvalidated_hypotheses']:
  prior={load(p).get('family') for p in list(PENDING.glob('*.json'))+list(COMPLETED.glob('*.json')) if load(p).get('lifecycle')}
  capacity=min(CONFIG['max_active_model_research']-active_slots(),CONFIG['max_unvalidated_hypotheses']-unvalidated_count)
  for family in (x for x in CONFIG['families'] if x not in prior):
   if capacity<=0: break
   num=1
   while exists(f'DISC-AUTO-FX-{num:04d}'):num+=1
   task_id=f'DISC-AUTO-FX-{num:04d}'
   task={'task_id':task_id,'project':'Trading Strategy Discovery','worker':'claude_code','lifecycle':True,'family':family,'objective':f'Return ONLY valid JSON for one FX M15 {family} hypothesis mechanically distinct from every prior rejected route. Freeze UTC rules, correct bid/ask long/short fills, explicit commission/slippage/swap assumptions, timestamped historical news exclusion, pre-registered IS/OOS split, and independent reproduction. No profitability claim, broker, order, purchase, or invented evidence.','response_contract':'json','required_fields':['candidate_id','mechanism','eligible_pairs','session_clock','entry_execution','exit_rules','cost_model','news_policy','data_provenance','sample_split','disqualifiers','independent_reproduction'],'required_literals':['m15','utc','bid','ask','commission','slippage','swap'],'prohibited_literals':[x.lower() for x in CONFIG['forbidden_indicators']],'max_output_tokens':1800,'status':'pending','autorun':True,'requires_spend':False,'requires_live_action':False}
   write(PENDING/f'{task_id}.json',task);made.append(f'{task_id}:research');prior.add(family);capacity-=1
 write(ROOT/'evidence'/'runtime'/'lifecycle.json',{'timestamp':datetime.now(timezone.utc).isoformat(),'created':made,'released':released,'active_model_routes':pending_model_routes(),'active_slots':active_slots(),'unresolved_candidates':unresolved_candidates(),'legacy_tasks_untouched':True})
 print(json.dumps({'created':made,'released':released}));return 0
if __name__=='__main__':raise SystemExit(main())
