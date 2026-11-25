#!/usr/bin/env python3
"""Compare primary and independent trade ledgers without approving a strategy."""
from __future__ import annotations
import argparse,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main()->int:
 p=argparse.ArgumentParser();p.add_argument('package',type=Path);a=p.parse_args();d=json.loads(a.package.read_text(encoding='utf-8'))
 keys=['candidate_id','primary_ledger_hash','independent_ledger_hash','frozen_rules_hash','data_source_hashes']
 missing=[k for k in keys if not d.get(k)]
 match=not missing and d['primary_ledger_hash']==d['independent_ledger_hash']
 r={'timestamp':datetime.now(timezone.utc).isoformat(),'candidate_id':d.get('candidate_id'),'decision':'REPLAY_MATCH' if match else 'NO_GO','missing':missing,'ledger_hash_match':match,'live_trading':False,'demo_orders':False,'broker_access':False}
 o=ROOT/'evidence'/'replay'/f"{d.get('candidate_id','unknown')}.json";o.parent.mkdir(parents=True,exist_ok=True);o.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8');print(json.dumps(r,indent=2));return 0 if match else 1
if __name__=='__main__':raise SystemExit(main())
