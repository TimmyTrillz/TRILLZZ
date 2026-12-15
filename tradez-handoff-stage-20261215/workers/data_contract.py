#!/usr/bin/env python3
"""Validate that a candidate has a sufficient, source-locked historical-data plan."""
from __future__ import annotations
import argparse,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('candidate',type=Path);a=p.parse_args();d=json.loads(a.candidate.read_text(encoding='utf-8'));c=d.get('candidate',{})
 text=json.dumps(c).lower(); missing=[]
 for term in ('bid','ask','utc','out-of-sample'):
  if term not in text:missing.append(term)
 result={'timestamp':datetime.now(timezone.utc).isoformat(),'task_id':d.get('task_id'),'candidate_id':c.get('candidate_id'),'decision':'DATA_CONTRACT_READY' if not missing else 'BLOCKED','missing_requirements':missing,'note':'This does not certify provider authenticity, full-history availability, or execution parity.','live_trading':False,'demo_orders':False,'broker_access':False}
 out=ROOT/'evidence'/'data-contracts'/f"{d.get('task_id','unknown')}.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result,indent=2));return 0 if not missing else 1
if __name__=='__main__':raise SystemExit(main())
