#!/usr/bin/env python3
"""Ingest closed UTC-labelled MT5 tick files; never starts MT5 or alters an account."""
from __future__ import annotations
import json,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; RAW=ROOT/'data'/'mt5-export'/'raw'
def main():
 processed=[];skipped=[]
 for path in sorted(RAW.glob('TRILLZZ_TICKS_*_*.csv')) if RAW.exists() else []:
  parts=path.stem.split('_');symbol=parts[2] if len(parts)>=4 else ''
  if not symbol: skipped.append({'file':path.name,'reason':'cannot infer symbol'});continue
  manifest=ROOT/'templates'/'mt5-tick-export-manifest.example.json'
  result=subprocess.run([sys.executable,str(ROOT/'workers'/'mt5_tick_ingest.py'),'--input',str(path),'--manifest',str(manifest),'--symbol',symbol],cwd=ROOT,text=True,capture_output=True,timeout=600)
  processed.append({'file':path.name,'exit_code':result.returncode,'stdout':result.stdout[-2000:],'stderr':result.stderr[-1000:]})
 out={'timestamp':datetime.now(timezone.utc).isoformat(),'mode':'read_only_local_watch','processed':processed,'skipped':skipped,'live_trading':False,'demo_orders':False,'broker_access':False}
 target=ROOT/'evidence'/'mt5-data-ingest'/'watch.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
