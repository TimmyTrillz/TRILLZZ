#!/usr/bin/env python3
"""Compare a limited set of BLS scheduled releases with the community calendar."""
import json
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
from calendar_quality import compare_anchor
ROOT=Path(__file__).resolve().parents[1]
MAPPINGS={'Employment Situation':['Non-Farm Employment Change'],'Consumer Price Index':['CPI m/m','Core CPI m/m','CPI y/y']}
def run():
 events=json.loads((ROOT/'data/calendar/forex_factory_historical_2007_2025.json').read_text(encoding='utf-8'))
 comparisons=[]
 for year in (2020,2021):
  official=json.loads((ROOT/'data/calendar/official'/f'bls-schedule-{year}.json').read_text(encoding='utf-8'))
  for row in official['events']:
   for prefix,names in MAPPINGS.items():
    if not row['event'].startswith(prefix+' for '):continue
    for name in names:
     anchor={'currency':'USD','event':name,'expected_utc':row['timestamp_utc'],'source':row['source'],'official_event':row['event']}
     comparisons.append(compare_anchor(events,anchor))
 totals=Counter(x['decision'] for x in comparisons)
 result={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'PARTIAL_SCHEDULE_CROSSCHECK_ONLY','counts':dict(totals),'comparisons':comparisons,'limitations':['Compares scheduled releases to a retrospective community snapshot; no assertion that releases occurred exactly on schedule.','Mappings cover only employment and CPI event labels; matching names may still require individual review.','Missing matches and mismatches are not automatically corrected.','Other USD and all AUD events require separate coverage.']}
 target=ROOT/'evidence/calendar-quality/bls-community-crosscheck.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
 return {'decision':result['decision'],'counts':dict(totals),'comparisons':len(comparisons)}
if __name__=='__main__':print(json.dumps(run(),indent=2))
