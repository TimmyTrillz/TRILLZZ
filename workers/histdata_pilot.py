#!/usr/bin/env python3
"""Acquire and validate one free HistData tick archive; fail closed on any mismatch."""
from __future__ import annotations
import json, subprocess, sys, urllib.request, zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
IMPORTER=Path(r'C:\Users\joshp\Downloads\TRILLZZ_QS10_DATA_PIPELINE_WINDOWS_20261124\TRILLZZ_QS10_DATA_GATE_20261124\qs10_histdata_import.py')
URL='https://www.histdata.com/download-free-forex-historical-data/?/ascii/tick-data-quotes/eurusd/2024/1'
RAW=ROOT/'data'/'histdata'/'raw'/'HISTDATA_COM_ASCII_EURUSD_T_202401.zip'
OUT=ROOT/'data'/'histdata'
STATE=ROOT/'evidence'/'data-acquisition'/'histdata-pilot.json'
def save(value):
 STATE.parent.mkdir(parents=True,exist_ok=True);STATE.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
def main():
 if STATE.exists(): print(json.dumps({'status':'PILOT_ALREADY_RECORDED'}));return 0
 if not IMPORTER.exists(): save({'timestamp':datetime.now(timezone.utc).isoformat(),'status':'SOURCE_ADAPTER_MISSING'});return 0
 try:
  RAW.parent.mkdir(parents=True,exist_ok=True)
  request=urllib.request.Request(URL,headers={'User-Agent':'TRILLZZ research data validator/1.0'})
  with urllib.request.urlopen(request,timeout=120) as response:
   payload=response.read()
  if not payload.startswith(b'PK'):
   raise ValueError('response was not a ZIP archive')
  RAW.write_bytes(payload)
  with zipfile.ZipFile(RAW) as archive:
   members=archive.namelist()
   if not members or not any('EURUSD' in x.upper() for x in members): raise ValueError('archive does not contain an EURUSD member')
  command=[sys.executable,str(IMPORTER),'--zip',str(RAW),'--root',str(OUT),'--symbol','eurusd','--month','2024-01']
  run=subprocess.run(command,cwd=ROOT,text=True,capture_output=True,timeout=1800)
  status='PILOT_PASS' if run.returncode==0 else 'SOURCE_ROUTE_FAILED'
  save({'timestamp':datetime.now(timezone.utc).isoformat(),'status':status,'source':'HistData Generic ASCII tick archive','source_url':URL,'command':command,'exit_code':run.returncode,'stdout':run.stdout[-12000:],'stderr':run.stderr[-4000:],'output_root':str(OUT),'timezone_rule':'fixed EST (UTC-05) for January only; independently audited by importer','live_trading':False,'demo_orders':False,'broker_access':False})
 except Exception as exc:
  save({'timestamp':datetime.now(timezone.utc).isoformat(),'status':'SOURCE_ROUTE_FAILED','source':'HistData Generic ASCII tick archive','source_url':URL,'error':str(exc),'next_action':'Rotate source; do not treat failed download as data.','live_trading':False})
 print(STATE.read_text(encoding='utf-8'));return 0
if __name__=='__main__':raise SystemExit(main())
