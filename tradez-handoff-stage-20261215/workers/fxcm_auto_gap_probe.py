#!/usr/bin/env python3
"""Once-daily source retry; preserve invalid responses and never merge quotes."""
import hashlib,json,subprocess
from datetime import datetime,timezone
from pathlib import Path
import fxcm_gap_probe
ROOT=Path(__file__).resolve().parents[1]
URL='https://tickdata.fxcorporate.com/AUDUSD/2020/52.csv.gz'
def run():
 now=datetime.now(timezone.utc);out=ROOT/'evidence/gap-probes/fxcm-auto-status.json';out.parent.mkdir(parents=True,exist_ok=True)
 if out.exists():
  previous=json.loads(out.read_text(encoding='utf-8'))
  if previous.get('attempt_date_utc')==now.date().isoformat():return previous
 folder=ROOT/'data/gap-probes/fxcm';folder.mkdir(parents=True,exist_ok=True);target=folder/'AUDUSD_2020_52.csv.gz';temp=folder/'AUDUSD_2020_52.download.tmp'
 decision='BLOCKED';reason='';response_hash=None
 try:
  if target.exists() and target.read_bytes()[:2]==b'\x1f\x8b':
   result=fxcm_gap_probe.probe('AUDUSD','2020-12-24T22:30:00Z');decision=result['decision'];reason='cached gzip requires coverage and provider review'
  else:
   command=['powershell','-NoProfile','-Command',"Invoke-WebRequest -UseBasicParsing -Uri '"+URL+"' -OutFile '"+str(temp)+"'"]
   proc=subprocess.run(command,capture_output=True,text=True,timeout=25)
   if proc.returncode or not temp.exists():raise ValueError('download failed: '+(proc.stderr or proc.stdout)[-400:])
   raw=temp.read_bytes();response_hash=hashlib.sha256(raw).hexdigest()
   if raw[:2]!=b'\x1f\x8b':raise ValueError('response is not gzip tick data; access or sign-in response rejected')
   temp.replace(target)
   result=fxcm_gap_probe.probe('AUDUSD','2020-12-24T22:30:00Z');decision=result['decision'];reason='downloaded gzip requires coverage and provider review'
 except (OSError,ValueError,subprocess.TimeoutExpired) as exc:reason=str(exc)
 result={'attempt_date_utc':now.date().isoformat(),'timestamp_utc':now.isoformat(),'source':URL,'decision':decision,'reason':reason,'response_sha256':response_hash,'limitations':['FXCM access can require sign-in; retries do not bypass it.','No quote has been merged into the EV source.','This probe only checks the first minute of the 15-minute interval.']}
 out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
