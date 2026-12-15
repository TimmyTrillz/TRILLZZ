#!/usr/bin/env python3
"""Validate local EVTradeLabs .json.gz M15 files before canonical promotion."""
from __future__ import annotations
import argparse,gzip,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser();p.add_argument('file',type=Path);p.add_argument('--symbol',required=True);a=p.parse_args();raw=a.file.read_bytes();rows=json.loads(gzip.decompress(raw));need={'ts','o','h','l','c','ao','ah','al','ac','v'}
 if not rows or not need.issubset(rows[0]):raise SystemExit('EVTradeLabs schema mismatch')
 if any(float(r['ao'])<float(r['o']) for r in rows):raise SystemExit('ask below bid')
 report={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'EVTRADELABS_FILE_VALIDATED','symbol':a.symbol.upper(),'rows':len(rows),'sha256':hashlib.sha256(raw).hexdigest(),'timezone':'UTC epoch seconds','schema':sorted(need),'limitations':['M15 bar bid/ask OHLC, not raw tick execution','Require full multi-year coverage and independent replay before promotion'],'live_trading':False}
 out=ROOT/'evidence'/'evtradelabs-ingest'/f'{a.symbol.upper()}_{a.file.stem}.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
