#!/usr/bin/env python3
"""Compatibility launcher for the durable one-file acquisition queue."""
from __future__ import annotations
import json,subprocess,sys,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='https://evtradelabs.com'
def legacy_main():
 catalog=json.load(urllib.request.urlopen(BASE+'/api/data/catalog',timeout=60))['files']; pairs={'EURUSD','GBPUSD','AUDUSD','USDJPY'}
 files=[x for x in catalog if x['symbol'] in pairs and x['tf']=='M15' and int(x['year'])<=2025]
 for x in files:
  out=ROOT/'data'/'evtradelabs'/'inbox'/x['key'];out.parent.mkdir(parents=True,exist_ok=True)
  evidence=ROOT/'evidence'/'evtradelabs-ingest'/f"{x['symbol']}_{Path(x['key']).stem}.json"
  if evidence.exists():continue
  # The public endpoint permits the Windows web client used for the manual
  # validation sample but rejects Python urllib from scheduled jobs.
  command=f"Invoke-WebRequest -Uri '{BASE+x['url']}' -OutFile '{out}' -UseBasicParsing"
  download=subprocess.run(['powershell','-NoProfile','-Command',command],capture_output=True,text=True,timeout=180)
  if download.returncode: raise RuntimeError(download.stderr[-1000:])
  run=subprocess.run([sys.executable,str(ROOT/'workers'/'evtradelabs_ingest.py'),str(out),'--symbol',x['symbol']],cwd=ROOT)
  if run.returncode:return run.returncode
 return 0
if __name__=='__main__':
 import runpy
 runpy.run_path(str(ROOT/'workers'/'evtradelabs_queue.py'),run_name='__main__')
