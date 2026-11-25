#!/usr/bin/env python3
"""Automatically ingest complete TrueFX archives already placed in the inbox."""
from __future__ import annotations
import json, os, re, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
INBOX=ROOT/'data'/'truefx'/'inbox'
STATE=ROOT/'evidence'/'truefx-data-ingest'/'watch.json'
PAIRS={'EURUSD','GBPUSD','USDJPY','AUDUSD','USDCHF','USDCAD','NZDUSD'}
def main():
 INBOX.mkdir(parents=True,exist_ok=True); processed=[]; skipped=[]
 for source in sorted(p for p in INBOX.iterdir() if p.is_file()):
  if source.suffix.lower() not in {'.csv','.zip','.gz'}: skipped.append({'file':source.name,'reason':'unsupported extension'});continue
  symbols=[p for p in PAIRS if p in source.name.upper().replace('/','')]
  if len(symbols)!=1: skipped.append({'file':source.name,'reason':'filename must include exactly one supported six-letter pair'});continue
  marker=ROOT/'evidence'/'truefx-data-ingest'/f'{symbols[0]}_{source.stem}.json'
  if marker.exists(): continue
  lock=source.with_name(source.name+'.processing')
  try:
   # Scheduler ticks can overlap a manual run.  One file is allowed one owner;
   # the next cycle will see its immutable evidence instead of retrying it.
   handle=os.open(lock,os.O_CREAT|os.O_EXCL|os.O_WRONLY);os.close(handle)
  except FileExistsError:
   skipped.append({'file':source.name,'reason':'another ingestion run owns this archive'});continue
  try:
   run=subprocess.run([sys.executable,str(ROOT/'workers'/'truefx_ingest.py'),str(source),'--symbol',symbols[0]],cwd=ROOT,text=True,capture_output=True,timeout=1800)
   processed.append({'file':source.name,'symbol':symbols[0],'exit_code':run.returncode,'stdout':run.stdout[-1000:],'stderr':run.stderr[-1000:]})
  finally:
   lock.unlink(missing_ok=True)
 STATE.parent.mkdir(parents=True,exist_ok=True)
 STATE.write_text(json.dumps({'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'WATCHING_TRUEFX_INBOX','inbox':str(INBOX.relative_to(ROOT)),'processed':processed,'skipped':skipped,'policy':'Only pre-downloaded files are read; no login, account creation, provider download or external order occurs.','live_trading':False,'demo_orders':False,'broker_access':False},indent=2)+'\n',encoding='utf-8')
 print(json.dumps({'processed':len(processed),'skipped':len(skipped)}))
if __name__=='__main__':main()
