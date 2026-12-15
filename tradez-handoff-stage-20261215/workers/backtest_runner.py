#!/usr/bin/env python3
"""Deterministic, fail-closed research backtest runner.

It deliberately refuses a run until a frozen specification and source-locked
BID/ASK CSV are supplied. It cannot open MT5, brokers, demo, or live orders.
"""
from __future__ import annotations
import argparse, csv, hashlib, json
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def digest(path: Path)->str:
 h=hashlib.sha256();h.update(path.read_bytes());return h.hexdigest()
def main()->int:
 p=argparse.ArgumentParser();p.add_argument('job',type=Path);a=p.parse_args();job=json.loads(a.job.read_text(encoding='utf-8'))
 spec=Path(job.get('frozen_spec','')); data=Path(job.get('bid_ask_csv','')); provenance=Path(job.get('provenance_gate',''))
 missing=[name for name,path in [('frozen_spec',spec),('bid_ask_csv',data),('provenance_gate',provenance)] if not path.exists()]
 required=['candidate_id','pair','strategy_adapter','cost_model','is_start','is_end','oos_start','oos_end']
 missing += [x for x in required if not job.get(x)]
 record={'timestamp':datetime.now(timezone.utc).isoformat(),'candidate_id':job.get('candidate_id'),'mode':'research_only','live_trading':False,'demo_orders':False,'broker_access':False}
 if missing:
  record.update({'decision':'BLOCKED','reason':'Missing frozen inputs or preregistered windows.','missing':missing})
 else:
  gate=json.loads(provenance.read_text(encoding='utf-8')); cost=job['cost_model']; required_costs=('commission_pips','slippage_pips','swap_model')
  if gate.get('decision')!='PASS' or digest(spec)!=job.get('frozen_spec_sha256') or any(k not in cost for k in required_costs):
   record.update({'decision':'BLOCKED','reason':'Provenance, frozen-spec hash, or explicit friction gate failed.'})
  elif job['strategy_adapter'] not in {'opening_range_breakout_v1','ny_pullback_continuation_v1'}:
   record.update({'decision':'BLOCKED','reason':'No reviewed deterministic adapter is registered for this candidate.'})
  else:
   with data.open(encoding='utf-8',newline='') as h: count=sum(1 for _ in csv.reader(h))-1
   record.update({'decision':'READY_FOR_ADAPTER_IMPLEMENTATION','data_sha256':digest(data),'rows':count,'reason':'Inputs are immutable. Adapter implementation and independent ledger review are still required before any result.'})
 out=ROOT/'evidence'/'backtests'/f"{job.get('candidate_id','unknown')}-preflight.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8');print(json.dumps(record,indent=2));return 0 if record['decision'].startswith('READY') else 1
if __name__=='__main__':raise SystemExit(main())
