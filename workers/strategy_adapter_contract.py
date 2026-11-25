#!/usr/bin/env python3
"""Create an implementation contract from a frozen candidate; never backtests it."""
from __future__ import annotations
import argparse,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('candidate',type=Path);a=p.parse_args();d=json.loads(a.candidate.read_text(encoding='utf-8'));c=d.get('candidate',{})
 needed=['candidate_id','entry_execution','exit_rules','cost_model','sample_split','independent_reproduction'];missing=[k for k in needed if not c.get(k)]
 out={'timestamp':datetime.now(timezone.utc).isoformat(),'task_id':d.get('task_id'),'candidate_id':c.get('candidate_id'),'candidate_sha256':sha(a.candidate),'decision':'READY_FOR_CODE_REVIEW' if not missing else 'BLOCKED','missing_rules':missing,'required_outputs':['versioned source','unit test vectors','bid/ask-aware ledger','separate IS/OOS reports','independent replay package'],'prohibitions':['No broker connection','No MT5 compile','No Strategy Tester run','No performance claim'],'live_trading':False,'demo_orders':False,'broker_access':False}
 target=ROOT/'evidence'/'adapter-contracts'/f"{d.get('task_id','unknown')}.json";target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(json.dumps(out,indent=2));return 0 if not missing else 1
if __name__=='__main__':raise SystemExit(main())
