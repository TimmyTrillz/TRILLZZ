#!/usr/bin/env python3
"""Fail-closed historical economic-calendar ingestion in UTC."""
from __future__ import annotations
import argparse,csv,hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 h=hashlib.sha256();h.update(p.read_bytes());return h.hexdigest()
def parse_utc(stamp):
 dt=datetime.fromisoformat(str(stamp).replace('Z','+00:00'))
 if dt.tzinfo is None or dt.utcoffset() is None:raise ValueError('timestamp must include an explicit timezone')
 return dt.astimezone(timezone.utc)
def main():
 p=argparse.ArgumentParser();p.add_argument('input',type=Path);p.add_argument('--source',required=True);a=p.parse_args();raw=json.loads(a.input.read_text()) if a.input.suffix=='.json' else list(csv.DictReader(a.input.open(encoding='utf-8')))
 rows=raw.get('events',raw) if isinstance(raw,dict) else raw;out=[]
 for i,x in enumerate(rows,1):
  stamp=x.get('timestamp_utc') or x.get('date_utc')
  if not stamp:raise SystemExit(f'row {i}: missing UTC timestamp')
  try:dt=parse_utc(stamp)
  except ValueError as exc:raise SystemExit(f'row {i}: invalid timestamp: {exc}')
  event=x.get('event') or x.get('Event') or x.get('category')
  if not event:raise SystemExit(f'row {i}: missing event')
  out.append({'timestamp_utc':dt.strftime('%Y-%m-%dT%H:%M:%SZ'),'country':x.get('country',''),'event':event,'importance':x.get('importance',''),'source':a.source})
 if not out:raise SystemExit('empty calendar')
 target=ROOT/'data'/'calendar'/f'{a.input.stem}.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(out,indent=2)+'\n')
 evidence={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'CALENDAR_INGESTED_FOR_PROVENANCE_REVIEW','source':a.source,'input_sha256':sha(a.input),'events':len(out),'first_utc':out[0]['timestamp_utc'],'last_utc':out[-1]['timestamp_utc'],'output':str(target.relative_to(ROOT)),'live_trading':False}
 e=ROOT/'evidence'/'calendar-ingest'/f'{a.input.stem}.json';e.parent.mkdir(parents=True,exist_ok=True);e.write_text(json.dumps(evidence,indent=2)+'\n');print(json.dumps(evidence))
if __name__=='__main__':main()
