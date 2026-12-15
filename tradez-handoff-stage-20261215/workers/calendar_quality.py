#!/usr/bin/env python3
"""Inventory news coverage without claiming a retrospective snapshot is point-in-time."""
import csv,hashlib,json
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def compare_anchor(events,anchor):
 expected=datetime.fromisoformat(anchor['expected_utc'].replace('Z','+00:00'))
 times=[]
 for event in events:
  if event.get('country')!=anchor['currency'] or event.get('event')!=anchor['event']: continue
  try:
   instant=datetime.fromisoformat(event['timestamp_utc'].replace('Z','+00:00'))
   if instant.tzinfo is None: continue
   if abs((instant-expected).total_seconds())<86400: times.append(event['timestamp_utc'])
  except (ValueError,KeyError,TypeError): continue
 # A correct duplicate cannot hide a conflicting time in the same event window.
 parsed=[datetime.fromisoformat(t.replace('Z','+00:00')) for t in times]
 return {**anchor,'snapshot_times':times,'decision':'MATCH' if parsed and all(t==expected for t in parsed) else 'MISMATCH'}
def audit(years,currencies):
 source=ROOT/'data'/'calendar'/'forex_factory_historical_2007_2025.json'
 events=json.loads(source.read_text(encoding='utf-8')); counts=Counter();invalid=0
 for event in events:
  try:
   dt=datetime.fromisoformat(event['timestamp_utc'].replace('Z','+00:00'))
   if dt.tzinfo is None: raise ValueError('timestamp has no timezone')
   if dt.year in years and event.get('country') in currencies: counts[(dt.year,event['country'],dt.month)]+=1
  except (ValueError,KeyError,TypeError): invalid+=1
 missing=[{'year':y,'currency':c,'month':m} for y in years for c in currencies for m in range(1,13) if not counts[(y,c,m)]]
 anchors=[{'currency':'USD','event':'Non-Farm Employment Change','expected_utc':'2021-01-08T13:30:00Z','source':'https://www.bls.gov/news.release/archives/empsit_01082021.htm'}]
 for date in ('2020-03-19','2020-11-03'):
  for event_name in ('Cash Rate','RBA Rate Statement'):
   anchors.append({'currency':'AUD','event':event_name,'expected_utc':date+'T03:30:00Z','source':'https://www.rba.gov.au/publications/rdp/2022/2022-02/event-study-of-announcement-effects.html'})
 comparisons=[]
 for anchor in anchors:
  if int(anchor['expected_utc'][:4]) not in years or anchor['currency'] not in currencies: continue
  comparisons.append(compare_anchor(events,anchor))
 midnight=Counter(); raw=ROOT/'data'/'calendar'/'raw'/'forex_factory_cache.csv'
 if raw.exists():
  with raw.open(encoding='utf-8-sig',newline='') as handle:
   for row in csv.DictReader(handle):
    try:
     dt=datetime.fromisoformat(row.get('DateTime','').replace('Z','+00:00'))
     if dt.tzinfo is not None and dt.year in years and row.get('Currency') in currencies and dt.hour==dt.minute==dt.second==0: midnight[str(dt.year)]+=1
    except (ValueError,TypeError): continue
 result={'timestamp':datetime.now(timezone.utc).isoformat(),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'years':years,'currencies':currencies,'events':sum(counts.values()),'empty_months':missing,'invalid_timestamps':invalid,'source_local_midnight_entries_requiring_review':dict(midnight),'official_anchor_checks':comparisons,'decision':'FAILED_OFFICIAL_TIMESTAMP_CHECK' if any(x['decision']=='MISMATCH' for x in comparisons) else 'RESEARCH_ONLY_NOT_POINT_IN_TIME','limitations':['Source-local midnight entries may be placeholders or real releases; do not infer their time.','Nonempty months do not prove all events are present.','Snapshot can contain revised or retrospectively updated schedules.','Event timestamps and releases require independent corroboration before a news exclusion gate can pass.']}
 target=ROOT/'evidence'/'calendar-quality'/('calendar-'+'-'.join(map(str,years))+'-'+'-'.join(currencies)+'.json');target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return result
if __name__=='__main__':print(json.dumps(audit([2020,2021],['AUD','USD']),indent=2))
