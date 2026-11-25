#!/usr/bin/env python3
"""Run one free, auditable BID/ASK pilot and report failure without stopping research."""
from __future__ import annotations
import json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
QS10=Path(r'C:\Users\joshp\Downloads\TRILLZZ_QS10_DATA_PIPELINE_WINDOWS_20261124\TRILLZZ_QS10_DATA_GATE_20261124\qs10_data.py')
OUT=ROOT/'data'/'dukascopy'
STATE=ROOT/'evidence'/'data-acquisition'/'free-pilot.json'
def write(value):
 STATE.parent.mkdir(parents=True,exist_ok=True)
 STATE.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
def main():
 if STATE.exists():
  previous=json.loads(STATE.read_text(encoding='utf-8'))
  print(json.dumps({'status':'PILOT_ALREADY_RECORDED','previous_status':previous.get('status')}));return 0
 if not QS10.exists():
  write({'timestamp':datetime.now(timezone.utc).isoformat(),'status':'SOURCE_ADAPTER_MISSING','source':'dukascopy-node','live_trading':False});return 0
 command=[sys.executable,str(QS10),'pilot','--root',str(OUT),'--execute']
 try:
  run=subprocess.run(command,cwd=ROOT,text=True,capture_output=True,timeout=1900)
  status='PILOT_PASS' if run.returncode==0 and (OUT/'PILOT_PASS.json').exists() else 'SOURCE_ROUTE_FAILED'
  write({'timestamp':datetime.now(timezone.utc).isoformat(),'status':status,'source':'dukascopy-node','command':command,'exit_code':run.returncode,'stdout':run.stdout[-12000:],'stderr':run.stderr[-4000:],'output_root':str(OUT),'next_action':'Run provenance gate only when PILOT_PASS; otherwise rotate to another free route.','live_trading':False,'demo_orders':False,'broker_access':False})
 except subprocess.TimeoutExpired:
  write({'timestamp':datetime.now(timezone.utc).isoformat(),'status':'SOURCE_ROUTE_TIMEOUT','source':'dukascopy-node','next_action':'Rotate source; do not retry continuously.','live_trading':False})
 print(STATE.read_text(encoding='utf-8'));return 0
if __name__=='__main__':raise SystemExit(main())
