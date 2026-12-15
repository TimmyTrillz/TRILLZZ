#!/usr/bin/env python3
"""Fail-closed promotion gate for any TRILLZZ candidate evidence package."""
from __future__ import annotations
import argparse, json
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REQUIRED=['frozen_rules_hash','data_source_hashes','bid_ask_coverage','cost_model','trade_ledger','out_of_sample','independent_replay']
def main()->int:
 p=argparse.ArgumentParser();p.add_argument('package',type=Path);a=p.parse_args();data=json.loads(a.package.read_text(encoding='utf-8'))
 missing=[x for x in REQUIRED if not data.get(x)]
 verdict='CANDIDATE_READY_FOR_DEMO_REVIEW' if not missing and not data.get('requires_live_action') else 'NO_GO'
 out={'timestamp':datetime.now(timezone.utc).isoformat(),'candidate_id':data.get('candidate_id'),'verdict':verdict,'missing_evidence':missing,'live_trading':False,'demo_orders':False,'reason':'All research gates present; human/demo gate still required.' if verdict.startswith('CANDIDATE') else 'Evidence package is incomplete or requests an unsafe action.'}
 target=ROOT/'evidence'/'gates'/f"{data.get('candidate_id','unknown')}.json";target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(json.dumps(out,indent=2));return 0 if verdict.startswith('CANDIDATE') else 1
if __name__=='__main__':raise SystemExit(main())
