#!/usr/bin/env python3
"""Extract actual publication timestamps from archived BLS releases."""
import hashlib,json,re,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
BASE='https://www.bls.gov/news.release/archives/'
def fetch(name):
 folder=ROOT/'data'/'calendar'/'raw'/'bls';folder.mkdir(parents=True,exist_ok=True);path=folder/name
 if not path.exists():
  url=BASE+name
  p=subprocess.run(['powershell','-NoProfile','-Command',f"Invoke-WebRequest -UseBasicParsing -Uri '{url}' -OutFile '{path}'"],capture_output=True,text=True,timeout=45)
  if p.returncode:raise RuntimeError((p.stderr or p.stdout)[-500:])
 return path
def collect(names):
 events=[];errors=[]
 for name in names:
  try:
   path=fetch(name);raw=path.read_bytes();body=re.sub(r'<[^>]+>',' ',raw.decode('utf-8',errors='replace'));body=re.sub(r'\s+',' ',body)
   m=re.search(r'(\d{1,2}):(\d{2})\s*([ap])\.?m\.?\s*\(ET\)\s*(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),?\s+([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})',body,re.I)
   if not m:raise ValueError('release timestamp not found')
   hour=int(m[1])%12+(12 if m[3].lower()=='p' else 0);date=datetime.strptime(f'{m[4]} {m[5]} {m[6]}','%B %d %Y');dt=date.replace(hour=hour,minute=int(m[2]),tzinfo=ZoneInfo('America/New_York')).astimezone(timezone.utc)
   events.append({'timestamp_utc':dt.isoformat(),'currency':'USD','event':'Employment Situation','source':BASE+name,'sha256':hashlib.sha256(raw).hexdigest()})
  except Exception as e:errors.append({'source':name,'reason':str(e)})
 out={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'PARTIAL_OFFICIAL_ARCHIVE_ONLY','events':events,'errors':errors,'limitations':['This covers BLS employment releases only, not the full AUD/USD economic calendar.','Actual release time is not proof of schedule known before the event.']}
 dest=ROOT/'evidence'/'calendar-quality'/'bls-employment-archive.json';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');return out
if __name__=='__main__':print(json.dumps(collect(sys.argv[1:]),indent=2))
