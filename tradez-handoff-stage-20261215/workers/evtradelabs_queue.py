#!/usr/bin/env python3
"""Durable one-file EVTradeLabs queue: checkpoint, retry, then continue."""
from __future__ import annotations
import json,subprocess,sys,urllib.request
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='https://evtradelabs.com';STATE=ROOT/'evidence'/'runtime'/'evtradelabs-queue.json'
def main():
 state=json.loads(STATE.read_text()) if STATE.exists() else {'done':[],'failures':{}}
 catalog_file=ROOT/'evidence'/'runtime'/'evtradelabs-catalog.json'
 cmd=f"Invoke-WebRequest -Uri '{BASE}/api/data/catalog' -OutFile '{catalog_file}' -UseBasicParsing"
 fetch=subprocess.run(['powershell','-NoProfile','-Command',cmd],capture_output=True,text=True,timeout=120)
 if fetch.returncode: raise RuntimeError(fetch.stderr[-1000:])
 catalog=json.loads(catalog_file.read_text(encoding='utf-8'))['files']; pairs={'EURUSD','GBPUSD','AUDUSD','USDJPY'}
 jobs=sorted((x for x in catalog if x['symbol'] in pairs and x['tf']=='M15' and int(x['year'])<=2025),key=lambda x:(x['symbol'],x['year']))
 job=next((x for x in jobs if x['key'] not in state['done']),None)
 if not job: print('complete');return
 out=ROOT/'data'/'evtradelabs'/'inbox'/job['key'];out.parent.mkdir(parents=True,exist_ok=True)
 try:
  cmd=f"Invoke-WebRequest -Uri '{BASE+job['url']}' -OutFile '{out}' -UseBasicParsing";r=subprocess.run(['powershell','-NoProfile','-Command',cmd],capture_output=True,text=True,timeout=180)
  if r.returncode:raise RuntimeError(r.stderr[-500:])
  r=subprocess.run([sys.executable,str(ROOT/'workers'/'evtradelabs_ingest.py'),str(out),'--symbol',job['symbol']],cwd=ROOT,capture_output=True,text=True,timeout=90)
  if r.returncode:raise RuntimeError(r.stderr[-500:])
  r=subprocess.run([sys.executable,str(ROOT/'workers'/'ev_canonical_audit.py'),str(out),job['symbol'],str(job['year'])],cwd=ROOT,capture_output=True,text=True,timeout=180)
  if r.returncode:raise RuntimeError('canonical audit failed: '+r.stderr[-500:])
  state['done'].append(job['key']);state['failures'].pop(job['key'],None);state['last']='validated '+job['key']
 except Exception as e:
  state['failures'][job['key']]=state['failures'].get(job['key'],0)+1;state['last']='retry '+job['key']+': '+str(e)
 state['updated']=datetime.now(timezone.utc).isoformat();STATE.parent.mkdir(parents=True,exist_ok=True);STATE.write_text(json.dumps(state,indent=2)+'\n');print(state['last'])
if __name__=='__main__':main()
