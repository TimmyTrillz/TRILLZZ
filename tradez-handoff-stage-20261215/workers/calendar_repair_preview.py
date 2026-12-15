#!/usr/bin/env python3
"""Propose source-attributed corrections; never mutate the input or validate a calendar."""
import hashlib,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run():
 src=ROOT/'evidence/calendar-quality/bls-community-crosscheck.json'
 cross=json.loads(src.read_text(encoding='utf-8')); proposals=[]
 for item in cross['comparisons']:
  # Only exact one-to-one candidate matches are eligible for human/source review.
  if item['decision']!='MISMATCH' or len(item['snapshot_times'])!=1: continue
  proposals.append({'event':item['event'],'currency':item['currency'],'snapshot_timestamp_utc':item['snapshot_times'][0],
                    'scheduled_timestamp_utc':item['expected_utc'],'official_schedule_event':item['official_event'],
                    'source':item['source'],'status':'PROPOSED_SCHEDULE_TIME_NOT_APPLIED'})
 result={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'REPAIR_PREVIEW_ONLY_NEWS_GATE_BLOCKED',
         'crosscheck_sha256':digest(src),'proposals':proposals,'limitations':['Schedule time is not proof of actual release or point-in-time availability.','Mappings and completeness require independent review.','Original source remains unchanged; preview cannot be used as a validated calendar.']}
 target=ROOT/'evidence/calendar-quality/repair-preview.json';target.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
 return {'decision':result['decision'],'proposals':len(proposals)}
if __name__=='__main__':print(json.dumps(run(),indent=2))
