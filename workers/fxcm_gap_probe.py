#!/usr/bin/env python3
"""Fetch an FXCM weekly tick file for source-separated gap investigation."""
import csv,gzip,hashlib,io,json,subprocess,sys
from datetime import datetime,timezone,timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def probe(symbol,stamp):
 dt=datetime.fromisoformat(stamp.replace('Z','+00:00')).astimezone(timezone.utc); year,week,_=dt.isocalendar()
 url=f'https://tickdata.fxcorporate.com/{symbol}/{year}/{week}.csv.gz';folder=ROOT/'data'/'gap-probes'/'fxcm';folder.mkdir(parents=True,exist_ok=True);path=folder/f'{symbol}_{year}_{week}.csv.gz'
 if not path.exists():
  result=subprocess.run(['powershell','-NoProfile','-Command',f"Invoke-WebRequest -UseBasicParsing -Uri '{url}' -OutFile '{path}'"],capture_output=True,text=True,timeout=180)
  if result.returncode: raise RuntimeError((result.stderr or result.stdout)[-500:])
 raw=path.read_bytes();found=[];header=[]
 if not raw.startswith(b'\x1f\x8b'):
  raise ValueError('FXCM returned a non-gzip response, possibly an access or sign-in page; no price data was accepted')
 with gzip.open(io.BytesIO(raw),'rt',encoding='utf-8-sig',newline='') as f:
  reader=csv.DictReader(f);header=reader.fieldnames or []
  for row in reader:
   for key,value in row.items():
    if value and (dt.strftime('%Y-%m-%d %H:%M') in value or dt.strftime('%Y-%m-%dT%H:%M') in value):
     found.append(row);break
 rec={'timestamp':datetime.now(timezone.utc).isoformat(),'source_url':url,'sha256':hashlib.sha256(raw).hexdigest(),'symbol':symbol,'target_interval_utc':dt.isoformat(),'header':header,'matching_minute_rows':len(found),'first_observation':found[0] if found else None,'decision':'FXCM_SOURCE_PROBE_REQUIRES_FORMAT_AND_COVERAGE_REVIEW','limitations':['Only the first minute of the target interval was searched.','Provider-specific quotes must not be silently merged into a different provider.']}
 out=ROOT/'evidence'/'gap-probes'/f'FXCM_{symbol}_{dt:%Y%m%d_%H%M}.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(rec,indent=2)+'\n',encoding='utf-8');return rec
if __name__=='__main__':print(json.dumps(probe(sys.argv[1],sys.argv[2]),indent=2))
