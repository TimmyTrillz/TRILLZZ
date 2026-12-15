#!/usr/bin/env python3
"""Load secondary official-sourced US calendar for corroboration, not validation."""
import csv,hashlib,json,subprocess
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
URL='https://huggingface.co/datasets/XOOMAR/us-economic-release-calendar/resolve/main/us-economic-release-calendar.csv'
def main():
 raw=ROOT/'data'/'calendar'/'raw'/'us-economic-release-calendar.csv';raw.parent.mkdir(parents=True,exist_ok=True)
 result=subprocess.run(['powershell','-NoProfile','-Command',f"Invoke-WebRequest -UseBasicParsing -Uri '{URL}' -OutFile '{raw}'"],capture_output=True,text=True,timeout=90)
 if result.returncode:raise RuntimeError((result.stderr or result.stdout)[-500:])
 events=[]
 with raw.open(encoding='utf-8-sig',newline='') as h:
  for row in csv.DictReader(h):
   dt=datetime.fromisoformat(row['scheduled_at'].replace('Z','+00:00'))
   if dt.tzinfo is None:raise ValueError('timestamp is missing UTC offset')
   events.append({'timestamp_utc':dt.astimezone(timezone.utc).isoformat(),'event':row['event_name'],'agency':row['source'],'period':row['period_label']})
 if not events:raise ValueError('empty calendar')
 evidence={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'PARTIAL_US_CORROBORATION_ONLY','source':URL,'sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),'events':len(events),'first_utc':min(x['timestamp_utc'] for x in events),'last_utc':max(x['timestamp_utc'] for x in events),'limitations':['Coverage is partial, especially historical BLS releases and all Australian releases.','Data is retrospective and cannot establish point-in-time availability.','All release timestamps require source comparison before news-filter use.']}
 target=ROOT/'evidence'/'calendar-quality'/'secondary-us-calendar.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8');return evidence
if __name__=='__main__':print(json.dumps(main(),indent=2))
