#!/usr/bin/env python3
"""Compare two independently produced, bid/ask trade ledgers without promotion."""
from __future__ import annotations
import argparse,csv,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
REQUIRED={'entry_utc','exit_utc','side','entry_price','exit_price','pnl_pips','commission_pips','slippage_pips'}
def sha(p:Path)->str:
 h=hashlib.sha256();h.update(p.read_bytes());return h.hexdigest()
def inspect(p:Path)->tuple[list[dict],list[str]]:
 with p.open(encoding='utf-8',newline='') as f:
  rows=list(csv.DictReader(f)); fields=set(rows[0]) if rows else set()
 return rows,sorted(REQUIRED-fields)
def main()->int:
 p=argparse.ArgumentParser();p.add_argument('package',type=Path);a=p.parse_args();d=json.loads(a.package.read_text(encoding='utf-8'))
 primary=Path(d.get('primary_ledger','')); independent=Path(d.get('independent_ledger','')); missing=[]
 for label,path in [('primary_ledger',primary),('independent_ledger',independent)]:
  if not path.exists():missing.append(label)
 if missing:
  r={'timestamp':datetime.now(timezone.utc).isoformat(),'candidate_id':d.get('candidate_id'),'decision':'NO_GO','missing':missing,'ledger_hash_match':False,'live_trading':False,'demo_orders':False,'broker_access':False}
 else:
  left,left_missing=inspect(primary);right,right_missing=inspect(independent); primary_hash=sha(primary);independent_hash=sha(independent)
  same=not left_missing and not right_missing and primary_hash==independent_hash and len(left)>=d.get('minimum_trade_count',50)
  r={'timestamp':datetime.now(timezone.utc).isoformat(),'candidate_id':d.get('candidate_id'),'decision':'REPLAY_MATCH' if same else 'NO_GO','primary_ledger_hash':primary_hash,'independent_ledger_hash':independent_hash,'primary_rows':len(left),'independent_rows':len(right),'primary_schema_missing':left_missing,'independent_schema_missing':right_missing,'minimum_trade_count':d.get('minimum_trade_count',50),'ledger_hash_match':primary_hash==independent_hash,'live_trading':False,'demo_orders':False,'broker_access':False}
 o=ROOT/'evidence'/'replay'/f"{d.get('candidate_id','unknown')}.json";o.parent.mkdir(parents=True,exist_ok=True);o.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8');print(json.dumps(r,indent=2));return 0 if r['decision']=='REPLAY_MATCH' else 1
if __name__=='__main__':raise SystemExit(main())
