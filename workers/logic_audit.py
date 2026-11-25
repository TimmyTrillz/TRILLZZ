#!/usr/bin/env python3
"""Deterministic pre-backtest audit for a frozen candidate specification."""
from __future__ import annotations
import argparse, json, re
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def main() -> int:
    parser=argparse.ArgumentParser(); parser.add_argument('--source',required=True); parser.add_argument('--task-id',required=True); args=parser.parse_args()
    source=ROOT/args.source; record=json.loads(source.read_text(encoding='utf-8')); candidate=record.get('candidate',{})
    entry=str(candidate.get('entry_execution','')).lower(); costs=str(candidate.get('cost_model','')).lower(); news=str(candidate.get('news_policy','')).lower()
    findings=[]
    if re.search(r'bullish[^.]{0,140}\bsell\b',entry): findings.append('FAIL: bullish breakout specifies sell-side entry; a long must open at ask.')
    if re.search(r'bearish[^.]{0,140}\bbuy\b',entry): findings.append('FAIL: bearish breakout specifies buy-side entry; a short must open at bid.')
    if 'slippage' not in costs or re.search(r'no slippage',costs): findings.append('FAIL: execution-cost model omits an adverse slippage assumption.')
    if 'commission' not in costs or re.search(r'no commission',costs): findings.append('FAIL: execution-cost model omits commission or an explicit zero-commission broker contract.')
    if 'retroactive' in news: findings.append('FAIL: news filter is described as retroactive; eligibility must use a timestamped historical calendar without future knowledge.')
    status='FAIL' if findings else 'PASS'
    output={'task_id':args.task_id,'source':args.source,'timestamp':datetime.now(timezone.utc).isoformat(),'gate':status,'findings':findings or ['PASS: no deterministic pre-backtest contradiction found.'],'live_trading':False,'broker_access':False,'demo_orders':False}
    path=ROOT/'evidence'/'audits'/f'{args.task_id}.json'; path.parent.mkdir(parents=True,exist_ok=True); path.write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(output)); return 0
if __name__=='__main__': raise SystemExit(main())
