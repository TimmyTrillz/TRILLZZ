#!/usr/bin/env python3
"""Maintain a free, no-key, forward economic calendar snapshot in UTC."""
from __future__ import annotations
import hashlib, json, subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
URL='https://showmytrades.com/api/public/calendar/v1?currency=EUR,USD,GBP,JPY,AUD&impact=high,medium&days=30'
RAW=ROOT/'data'/'calendar'/'raw'/'showmytrades_forward.json'
OUT=ROOT/'data'/'calendar'/'showmytrades_forward.json'
EVIDENCE=ROOT/'evidence'/'calendar-ingest'/'showmytrades_forward.json'

def fetch():
 RAW.parent.mkdir(parents=True,exist_ok=True)
 command=['powershell','-NoProfile','-Command',"Invoke-WebRequest -UseBasicParsing -Uri '"+URL+"' -OutFile '"+str(RAW)+"'"]
 result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=45)
 if result.returncode: raise SystemExit((result.stderr or result.stdout).strip()[-500:])

def main():
 fetch()
 payload=json.loads(RAW.read_text(encoding='utf-8'))
 events=[]
 for item in payload.get('events',[]):
  timestamp=item.get('time'); title=item.get('title'); currency=item.get('currency')
  if not(timestamp and title and currency): continue
  dt=datetime.fromisoformat(timestamp.replace('Z','+00:00')).astimezone(timezone.utc)
  events.append({'timestamp_utc':dt.strftime('%Y-%m-%dT%H:%M:%SZ'),'country':currency,'event':title,'importance':item.get('impact',''),'event_id':item.get('id',''),'source':'ShowMyTrades public calendar API'})
 if not events: raise SystemExit('forward calendar response contained no usable events')
 OUT.write_text(json.dumps(events,indent=2)+'\n',encoding='utf-8')
 proof={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'FORWARD_CALENDAR_INGESTED','source_url':URL,'source_sha256':hashlib.sha256(RAW.read_bytes()).hexdigest(),'events':len(events),'first_utc':events[0]['timestamp_utc'],'last_utc':events[-1]['timestamp_utc'],'limitations':['Forward window only; not a historical backtest calendar.','Schedule changes are possible; refresh is scheduled every 30 minutes.'],'output':str(OUT.relative_to(ROOT)),'live_trading':False,'demo_orders':False,'broker_access':False}
 EVIDENCE.parent.mkdir(parents=True,exist_ok=True);EVIDENCE.write_text(json.dumps(proof,indent=2)+'\n',encoding='utf-8');print(json.dumps(proof))
if __name__=='__main__': main()
