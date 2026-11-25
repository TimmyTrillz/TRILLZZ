#!/usr/bin/env python3
"""Request EVTradeLabs' public bulk ZIP for all required closed-year M15 files."""
from __future__ import annotations
import json,subprocess
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];RUNTIME=ROOT/'evidence'/'runtime'
def main():
 catalog=json.loads((RUNTIME/'evtradelabs-catalog.json').read_text())['files'];pairs={'EURUSD','GBPUSD','AUDUSD','USDJPY'}
 keys=[x['key'] for x in catalog if x['symbol'] in pairs and x['tf']=='M15' and int(x['year'])<=2025]
 body=json.dumps({'keys':keys}).replace("'","''");out=ROOT/'data'/'evtradelabs'/'bulk'/'evtradelabs-m15.zip';out.parent.mkdir(parents=True,exist_ok=True)
 cmd=f"Invoke-WebRequest -Uri 'https://evtradelabs.com/api/data/zip' -Method POST -ContentType 'application/json' -Body '{body}' -OutFile '{out}' -UseBasicParsing"
 r=subprocess.run(['powershell','-NoProfile','-Command',cmd],capture_output=True,text=True,timeout=600)
 state={'timestamp':datetime.now(timezone.utc).isoformat(),'files_requested':len(keys),'exit_code':r.returncode,'output':str(out),'bytes':out.stat().st_size if out.exists() else 0,'stderr':r.stderr[-500:]}
 (RUNTIME/'evtradelabs-bulk.json').write_text(json.dumps(state,indent=2)+'\n');print(json.dumps(state))
if __name__=='__main__':main()
