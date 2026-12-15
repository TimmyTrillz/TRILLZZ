#!/usr/bin/env python3
"""Locate intraday gaps and compare available independent canonical sources."""
import csv,hashlib,json
from datetime import datetime,timedelta,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def utc_key(value):
 dt=datetime.fromisoformat(value.replace('Z','+00:00'))
 if dt.tzinfo is None: raise ValueError('timestamp lacks a timezone; do not infer UTC')
 return dt.astimezone(timezone.utc).isoformat()
def reconcile(symbol,year):
 source=ROOT/'data'/'evtradelabs'/'canonical'/f'{symbol}_{year}_M15.csv'
 with source.open(newline='',encoding='utf-8') as h: rows=list(csv.DictReader(h))
 gaps=[]
 for a,b in zip(rows,rows[1:]):
  start=datetime.fromisoformat(a['timestamp_utc'].replace('Z','+00:00'));end=datetime.fromisoformat(b['timestamp_utc'].replace('Z','+00:00'))
  if end.date()==start.date() and (end-start)>timedelta(minutes=15):
   t=start+timedelta(minutes=15)
   while t<end:
    gaps.append({'timestamp_utc':t.isoformat(),'classification':'UNRESOLVED','alternate_observations':[]});t+=timedelta(minutes=15)
 wanted={g['timestamp_utc']:g for g in gaps}
 for folder in ('data/truefx/canonical','data/histdata/canonical','data/mt5-export'):
  for file in (ROOT/folder).glob(f'{symbol}*.csv'):
   try:
    with file.open(newline='',encoding='utf-8') as h:
     for row in csv.DictReader(h):
      try: ts=utc_key(row['timestamp_utc'])
      except (ValueError,KeyError): continue
      if ts in wanted: wanted[ts]['alternate_observations'].append({'source':str(file.relative_to(ROOT)),'row':row})
   except OSError: continue
 for g in gaps:
  if g['alternate_observations']:g['classification']='ALTERNATE_OBSERVATION_REQUIRES_SOURCE_AND_BROKER_REVIEW'
 report={'symbol':symbol,'year':year,'timestamp':datetime.now(timezone.utc).isoformat(),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'gaps':gaps,'decision':'UNRESOLVED_REQUIRES_REVIEW' if gaps else 'NO_SAME_DAY_GAPS_DETECTED','limitations':['Same-day audit does not establish complete market coverage.','Different providers must not be silently merged.']}
 out=ROOT/'evidence'/'gap-reconciliation'/f'{symbol}_{year}.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');return report
if __name__=='__main__':
 import sys
 print(json.dumps(reconcile(sys.argv[1],int(sys.argv[2])),indent=2))
