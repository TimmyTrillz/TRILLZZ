#!/usr/bin/env python3
"""Download/validate all free closed-year M15 files required by TRILLZZ."""
from __future__ import annotations
import json,subprocess,sys,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='https://evtradelabs.com'
def main():
 catalog=json.load(urllib.request.urlopen(BASE+'/api/data/catalog',timeout=60))['files']; pairs={'EURUSD','GBPUSD','AUDUSD','USDJPY'}
 files=[x for x in catalog if x['symbol'] in pairs and x['tf']=='M15' and int(x['year'])<=2025]
 for x in files:
  out=ROOT/'data'/'evtradelabs'/'inbox'/x['key'];out.parent.mkdir(parents=True,exist_ok=True)
  evidence=ROOT/'evidence'/'evtradelabs-ingest'/f"{x['symbol']}_{Path(x['key']).stem}.json"
  if evidence.exists():continue
  request=urllib.request.Request(BASE+x['url'],headers={'User-Agent':'TRILLZZ research validator/1.0','Referer':BASE+'/data'})
  with urllib.request.urlopen(request,timeout=120) as response: out.write_bytes(response.read())
  run=subprocess.run([sys.executable,str(ROOT/'workers'/'evtradelabs_ingest.py'),str(out),'--symbol',x['symbol']],cwd=ROOT)
  if run.returncode:return run.returncode
 return 0
if __name__=='__main__':raise SystemExit(main())
