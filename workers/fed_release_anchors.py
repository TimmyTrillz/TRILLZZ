#!/usr/bin/env python3
"""Individual official Federal Reserve statement times; partial coverage only."""
import json
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
ANCHORS=[('2020-09-16T14:00:00','https://www.federalreserve.gov/newsevents/pressreleases/monetary20200916a.htm'),('2020-12-16T14:00:00','https://www.federalreserve.gov/newsevents/pressreleases/monetary20201216a.htm'),('2021-12-15T14:00:00','https://www.federalreserve.gov/newsevents/pressreleases/monetary20211215a.htm')]
def run():
 events=[]
 for stamp,url in ANCHORS:
  local=datetime.fromisoformat(stamp).replace(tzinfo=ZoneInfo('America/New_York'))
  events.append({'event':'FOMC statement','currency':'USD','timestamp_utc':local.astimezone(timezone.utc).isoformat().replace('+00:00','Z'),'source':url})
 result={'decision':'PARTIAL_OFFICIAL_FED_ANCHORS_ONLY','events':events,'limitations':['Three individual statements only; unscheduled decisions and other news are missing.','Release notices do not establish the complete point-in-time schedule.']}
 out=ROOT/'data/calendar/official/fed-statement-anchors.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return {'decision':result['decision'],'events':len(events)}
if __name__=='__main__':print(json.dumps(run(),indent=2))
