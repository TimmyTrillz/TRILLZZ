#!/usr/bin/env python3
"""Create the next bounded safe task from completed evidence milestones."""
from __future__ import annotations
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]; COMPLETED=ROOT/'queue'/'completed'; PENDING=ROOT/'queue'/'pending'; RUNTIME=ROOT/'evidence'/'runtime'
def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))
def exists(task_id: str) -> bool:
    return any(task_id in p.name for p in list(PENDING.glob('*.json'))+list(COMPLETED.glob('*.json')))
def put(name: str, body: dict) -> None:
    (PENDING/name).write_text(json.dumps(body,indent=2)+'\n',encoding='utf-8')
def text_response(record: dict) -> str:
    return ''.join(block.get('text','') for block in record.get('response',{}).get('content',[]) if block.get('type')=='text').strip()
def parse_json_response(record: dict) -> dict | None:
    raw=text_response(record)
    raw=re.sub(r'^```json\s*|\s*```$','',raw,flags=re.I).strip()
    try: return json.loads(raw)
    except json.JSONDecodeError: return None
def main() -> int:
    made=[]
    if exists('FX-DATA-0001') and not exists('FX-DATA-0002'):
        put('FX-DATA-0002-coverage-audit.json',{'task_id':'FX-DATA-0002','project':'Project Status Audit','worker':'windows_local','local_action':'coverage_audit','working_directory':'C:\\Users\\joshp\\Downloads\\TRILLZZ_QS10_DATA_PIPELINE_WINDOWS_20261124\\TRILLZZ_QS10_DATA_GATE_20261124','objective':'Read-only coverage audit of canonical BID/ASK files; record headers, row counts and first/last records.','status':'pending','autorun':True,'requires_spend':False,'requires_live_action':False}); made.append('FX-DATA-0002')
    if exists('DISC-FX-0004') and not exists('DISC-FX-0101'):
        put('DISC-FX-0101-london-breakout.json',{'task_id':'DISC-FX-0101','project':'Trading Strategy Discovery','worker':'claude_code','objective':'Return ONLY valid JSON for one FX M15 London-opening-range breakout CONTINUATION hypothesis, mechanically distinct from ALS-01 session-sweep reversal and QS09. No Bollinger, RSI, EMA, ATR or oscillator. Rules must be frozen, use UTC and bid/ask execution, and make no profitability claim or trading action.','response_contract':'json','required_fields':['candidate_id','mechanism','eligible_pairs','session_clock','range_definition','breakout_rule','entry_execution','exit_rules','cost_model','news_policy','data_provenance','sample_split','disqualifiers','independent_reproduction'],'required_literals':['london','breakout','m15','bid','ask'],'prohibited_literals':['bollinger','rsi','ema','atr','oscillator'],'max_output_tokens':1800,'status':'pending','autorun':True,'requires_spend':False,'requires_live_action':False}); made.append('DISC-FX-0101')
    result=ROOT/'evidence'/'discovery'/'DISC-FX-0101-result-v2.json'
    dispatch=ROOT/'evidence'/'controller'/'DISC-FX-0101-dispatch.json'
    if exists('DISC-FX-0101') and dispatch.exists() and not result.exists():
        source=load(dispatch); candidate=parse_json_response(source)
        if source.get('decision')=='MODEL_RESPONSE_CAPTURED' and candidate:
            result.parent.mkdir(parents=True,exist_ok=True); result.write_text(json.dumps({'task_id':'DISC-FX-0101','project':'Trading Strategy Discovery','summary':'Frozen FX hypothesis only; no empirical result, ledger, broker cost verification or promotion.','candidate':candidate,'claims':[],'evidence_paths':['evidence/controller/DISC-FX-0101-dispatch.json'],'tests_run':['structured artifact validation'],'blockers':['Independent logic audit required before code or backtest.','Long/short fill sides and incomplete execution-cost assumptions require adversarial review.'],'requires_spend':False,'requires_live_action':False},indent=2)+'\n'); made.append('DISC-FX-0101-result')
    if result.exists() and not exists('REVIEW-DISC-FX-0101'):
        put('REVIEW-DISC-FX-0101.json',{'task_id':'REVIEW-DISC-FX-0101','project':'Trading Audit Summary','worker':'reviewer','review_source':'evidence/discovery/DISC-FX-0101-result-v2.json','objective':'Independent evidence review only.','status':'pending','autorun':True,'requires_spend':False,'requires_live_action':False}); made.append('REVIEW-DISC-FX-0101')
    review=ROOT/'evidence'/'controller'/'review'/'DISC-FX-0101-review.json'
    state_file=ROOT/'evidence'/'orchestration'/'DISC-FX-0101-state.json'
    if review.exists() and load(review).get('decision')=='REVIEW_CAPTURED' and not state_file.exists():
        review_record=load(review); review_text=text_response(review_record).lower()
        decision='CONTINUE — logic audit required' if re.search(r'decision:\s*`?continue',review_text) else 'NO-GO — research only'
        state_file.parent.mkdir(parents=True,exist_ok=True)
        state_file.write_text(json.dumps({'task_id':'DISC-FX-0101','decision':decision,'review_record':'evidence/controller/review/DISC-FX-0101-review.json','next_route':'DISC-FX-0102 only after preserved rejection/audit evidence','live_trading':False,'broker_access':False,'note':'A captured review is evidence review, never strategy approval.'},indent=2)+'\n',encoding='utf-8')
        made.append('DISC-FX-0101-state')
        if decision.startswith('CONTINUE') and not exists('DISC-FX-0101-AUDIT-001'):
            put('DISC-FX-0101-AUDIT-001.json',{'task_id':'DISC-FX-0101-AUDIT-001','project':'Trading Audit Summary','worker':'windows_local','local_action':'logic_audit','review_source':'evidence/discovery/DISC-FX-0101-result-v2.json','objective':'Deterministic bid/ask, cost-model and look-ahead audit before any backtest.','status':'pending','autorun':True,'requires_spend':False,'requires_live_action':False})
            made.append('DISC-FX-0101-AUDIT-001')
    audit=ROOT/'evidence'/'audits'/'DISC-FX-0101-AUDIT-001.json'
    if audit.exists() and load(audit).get('gate')=='FAIL' and not exists('DISC-FX-0102'):
        put('DISC-FX-0102-ny-session-pullback.json',{'task_id':'DISC-FX-0102','project':'Trading Strategy Discovery','worker':'claude_code','objective':'Return ONLY valid JSON for one FX M15 New York-session pullback-continuation hypothesis mechanically distinct from QS09, ALS-01, and London-opening-range breakouts. Use fixed UTC rules, executable bid/ask fills, explicit commission, spread and adverse slippage assumptions, and no profitability claim or trading action.','response_contract':'json','required_fields':['candidate_id','mechanism','eligible_pairs','session_clock','trend_definition','pullback_rule','entry_execution','exit_rules','cost_model','news_policy','data_provenance','sample_split','disqualifiers','independent_reproduction'],'required_literals':['new york','pullback','m15','bid','ask','commission','slippage'],'prohibited_literals':['bollinger','rsi','ema','atr','oscillator'],'max_output_tokens':1800,'status':'pending','autorun':True,'requires_spend':False,'requires_live_action':False})
        made.append('DISC-FX-0102')
    # The candidate-to-review hand-off is repeated for every new distinct route.
    result2=ROOT/'evidence'/'discovery'/'DISC-FX-0102-result-v1.json'
    dispatch2=ROOT/'evidence'/'controller'/'DISC-FX-0102-dispatch.json'
    if exists('DISC-FX-0102') and dispatch2.exists() and not result2.exists():
        source2=load(dispatch2); candidate2=parse_json_response(source2)
        if source2.get('decision')=='MODEL_RESPONSE_CAPTURED' and candidate2:
            result2.parent.mkdir(parents=True,exist_ok=True); result2.write_text(json.dumps({'task_id':'DISC-FX-0102','project':'Trading Strategy Discovery','summary':'Frozen FX hypothesis only; no empirical result, ledger, broker cost verification or promotion.','candidate':candidate2,'claims':[],'evidence_paths':['evidence/controller/DISC-FX-0102-dispatch.json'],'tests_run':['structured artifact validation'],'blockers':['Independent logic audit required before code or backtest.'],'requires_spend':False,'requires_live_action':False},indent=2)+'\n',encoding='utf-8'); made.append('DISC-FX-0102-result')
    if result2.exists() and not exists('REVIEW-DISC-FX-0102'):
        put('REVIEW-DISC-FX-0102.json',{'task_id':'REVIEW-DISC-FX-0102','project':'Trading Audit Summary','worker':'reviewer','review_source':'evidence/discovery/DISC-FX-0102-result-v1.json','objective':'Independent evidence review only.','status':'pending','autorun':True,'requires_spend':False,'requires_live_action':False}); made.append('REVIEW-DISC-FX-0102')
    generic=subprocess.run([sys.executable,str(ROOT/'workers'/'lifecycle.py')],cwd=ROOT,text=True,capture_output=True,timeout=30)
    subprocess.run([sys.executable,str(ROOT/'workers'/'portfolio_controller.py')],cwd=ROOT,text=True,capture_output=True,timeout=30)
    subprocess.run([sys.executable,str(ROOT/'workers'/'queue_governor.py')],cwd=ROOT,text=True,capture_output=True,timeout=30)
    subprocess.run([sys.executable,str(ROOT/'workers'/'mt5_tick_watch.py')],cwd=ROOT,text=True,capture_output=True,timeout=30)
    subprocess.run([sys.executable,str(ROOT/'workers'/'truefx_watch.py')],cwd=ROOT,text=True,capture_output=True,timeout=30)
    subprocess.run([sys.executable,str(ROOT/'workers'/'data_orchestrator.py')],cwd=ROOT,text=True,capture_output=True,timeout=30)
    subprocess.run([sys.executable,str(ROOT/'workers'/'data_failover.py')],cwd=ROOT,text=True,capture_output=True,timeout=30)
    RUNTIME.mkdir(parents=True,exist_ok=True); (RUNTIME/'orchestrator.json').write_text(json.dumps({'timestamp':datetime.now(timezone.utc).isoformat(),'created':made,'lifecycle_stdout':generic.stdout[-4000:],'lifecycle_exit_code':generic.returncode},indent=2)+'\n',encoding='utf-8'); print(json.dumps({'created':made})); return 0
if __name__=='__main__': raise SystemExit(main())
