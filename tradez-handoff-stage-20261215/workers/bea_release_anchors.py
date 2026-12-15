#!/usr/bin/env python3
"""Individually published BEA release-time anchors; not a complete calendar."""
import json
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
ANCHORS=[
 ('2020-04-29T08:30:00','GDP Q1 2020 advance estimate','https://www.bea.gov/sites/default/files/2020-05/gdp1q20_adv.pdf'),
 ('2020-07-30T08:30:00','GDP Q2 2020 advance estimate','https://www.bea.gov/sites/default/files/2020-07/gdp2q20_adv.pdf'),
 ('2020-10-29T08:30:00','GDP Q3 2020 advance estimate','https://www.bea.gov/sites/default/files/2020-10/gdp3q20_adv.pdf'),
 ('2020-12-22T08:30:00','GDP Q3 2020 third estimate','https://www.bea.gov/sites/default/files/2020-12/gdp3q20_3rd.pdf')]
def ingest():
 events=[]
 for stamp,title,url in ANCHORS:
  local=datetime.fromisoformat(stamp).replace(tzinfo=ZoneInfo('America/New_York'))
  events.append({'event':title,'currency':'USD','timestamp_utc':local.astimezone(timezone.utc).isoformat().replace('+00:00','Z'),'timestamp_local':local.isoformat(),'source':url})
 output=ROOT/'data/calendar/official/bea-release-anchors-2020.json';output.parent.mkdir(parents=True,exist_ok=True)
 result={'decision':'PARTIAL_OFFICIAL_BEA_RELEASE_ANCHORS_ONLY','events':events,'limitations':['Only four GDP releases; not a complete US or Australian calendar.','Embargo times reflect official release notices, not point-in-time calendar availability.']}
 output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return {'events':len(events),'decision':result['decision']}
if __name__=='__main__':print(json.dumps(ingest(),indent=2))
