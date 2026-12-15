#!/usr/bin/env python3
"""Register a hashed M15 development archive without promoting it to validation."""
from __future__ import annotations
import argparse,csv,hashlib,io,json,zipfile
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('--checksum',type=Path,required=True);a=p.parse_args()
 archive=a.archive.resolve(); expected=a.checksum.read_text(encoding='utf-8').split()[0].lower();actual=sha(archive)
 if actual!=expected:raise SystemExit('checksum mismatch: archive is quarantined')
 with zipfile.ZipFile(archive) as z:
  manifest=z.read('HISTORY_MANIFEST.csv').decode('utf-8'); rows=list(csv.DictReader(io.StringIO(manifest)))
  readme=z.read('README.md').decode('utf-8')
 symbols=sorted({r['symbol'] for r in rows});years=sorted({r['year'] for r in rows})
 report={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'RESEARCH_ONLY_DEVELOPMENT_ARCHIVE_REGISTERED','archive':str(archive),'sha256':actual,'symbols':symbols,'years':{'first':years[0],'last':years[-1],'chunks':len(rows)},'schema':'M15 bid OHLC plus bar-level spread_points','prohibitions':['Not separate bid/ask execution data','Do not reconstruct ask prices','Do not use as untouched out-of-sample evidence','Do not use for profitability, funded-account, demo or live-deployment approval'],'next_automatic_action':'Use only for hypothesis development and deterministic logic tests; require separate validation-grade BID/ASK package before backtest promotion.','live_trading':False,'demo_orders':False,'broker_access':False}
 target=ROOT/'evidence'/'development-data'/'metaquotes-demo-m15-2010-2024.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
