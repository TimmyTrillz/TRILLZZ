#!/usr/bin/env python3
"""Create the next bounded safe task from completed evidence milestones."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]; COMPLETED=ROOT/'queue'/'completed'; PENDING=ROOT/'queue'/'pending'; RUNTIME=ROOT/'evidence'/'runtime'
def exists(task_id: str) -> bool:
    return any(task_id in p.name for p in list(PENDING.glob('*.json'))+list(COMPLETED.glob('*.json')))
def put(name: str, body: dict) -> None:
    (PENDING/name).write_text(json.dumps(body,indent=2)+'\n',encoding='utf-8')
def main() -> int:
    made=[]
    if exists('FX-DATA-0001') and not exists('FX-DATA-0002'):
        put('FX-DATA-0002-coverage-audit.json',{'task_id':'FX-DATA-0002','project':'Project Status Audit','worker':'windows_local','local_action':'coverage_audit','working_directory':'C:\\Users\\joshp\\Downloads\\TRILLZZ_QS10_DATA_PIPELINE_WINDOWS_20261124\\TRILLZZ_QS10_DATA_GATE_20261124','objective':'Read-only coverage audit of canonical BID/ASK files; record headers, row counts and first/last records.','status':'pending','autorun':True,'requires_spend':False,'requires_live_action':False}); made.append('FX-DATA-0002')
    if exists('DISC-FX-0004') and not exists('DISC-FX-0101'):
        put('DISC-FX-0101-london-breakout.json',{'task_id':'DISC-FX-0101','project':'Trading Strategy Discovery','worker':'claude_code','objective':'Return ONLY valid JSON for one FX M15 London-opening-range breakout CONTINUATION hypothesis, mechanically distinct from ALS-01 session-sweep reversal and QS09. No Bollinger, RSI, EMA, ATR or oscillator. Rules must be frozen, use UTC and bid/ask execution, and make no profitability claim or trading action.','response_contract':'json','required_fields':['candidate_id','mechanism','eligible_pairs','session_clock','range_definition','breakout_rule','entry_execution','exit_rules','cost_model','news_policy','data_provenance','sample_split','disqualifiers','independent_reproduction'],'required_literals':['london','breakout','m15','bid','ask'],'prohibited_literals':['bollinger','rsi','ema','atr','oscillator'],'max_output_tokens':1800,'status':'pending','autorun':True,'requires_spend':False,'requires_live_action':False}); made.append('DISC-FX-0101')
    RUNTIME.mkdir(parents=True,exist_ok=True); (RUNTIME/'orchestrator.json').write_text(json.dumps({'timestamp':datetime.now(timezone.utc).isoformat(),'created':made},indent=2)+'\n',encoding='utf-8'); print(json.dumps({'created':made})); return 0
if __name__=='__main__': raise SystemExit(main())
