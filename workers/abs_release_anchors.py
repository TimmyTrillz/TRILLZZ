#!/usr/bin/env python3
"""Record individual ABS published times; not a complete Australian calendar."""
import json
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
ANCHORS=[
 ('2020-07-16T11:30:00','Labour Force, Australia, June 2020','https://www.abs.gov.au/articles/flows-and-out-employment-and-unemployment'),
 ('2020-09-17T11:30:00','Labour Force, Australia, August 2020','https://www.abs.gov.au/articles/state-and-territory-employment-and-hours-worked'),
 ('2021-02-18T11:30:00','Labour Force, Australia, January 2021','https://www.abs.gov.au/articles/insights-hours-worked-january-2021'),
 ('2021-04-15T11:30:00','Labour Force, Australia, March 2021','https://www.abs.gov.au/media-centre/media-releases/hours-worked-recover-pre-covid-level'),
 ('2021-06-17T11:30:00','Labour Force, Australia, May 2021','https://www.abs.gov.au/media-centre/media-releases/unemployment-rate-falls-51-employment-115000'),
 ('2021-07-15T11:30:00','Labour Force, Australia, June 2021','https://www.abs.gov.au/media-centre/media-releases/unemployment-rate-falls-49'),
 ('2021-09-16T11:30:00','Labour Force, Australia, August 2021','https://www.abs.gov.au/media-centre/media-releases/employment-and-hours-fall-lockdowns-increase'),
 ('2021-10-14T11:30:00','Labour Force, Australia, September 2021','https://www.abs.gov.au/media-centre/media-releases/employment-and-hours-below-pre-pandemic-levels'),
 ('2021-11-11T11:30:00','Labour Force, Australia, October 2021','https://www.abs.gov.au/media-centre/media-releases/participation-increases-ahead-lockdowns-easing'),
 ('2021-12-16T11:30:00','Labour Force, Australia, November 2021','https://www.abs.gov.au/media-centre/media-releases/employment-rebounds-366000-after-lockdowns-end'),
]
def ingest():
 events=[]
 for dt,title,url in ANCHORS:
  local=datetime.fromisoformat(dt).replace(tzinfo=ZoneInfo('Australia/Sydney'))
  events.append({'event':title,'currency':'AUD','timestamp_utc':local.astimezone(timezone.utc).isoformat().replace('+00:00','Z'),'timestamp_local':local.isoformat(),'source':url})
 output=ROOT/'data/calendar/official/abs-release-anchors.json';output.parent.mkdir(parents=True,exist_ok=True)
 result={'decision':'PARTIAL_OFFICIAL_ABS_ANCHORS_ONLY','events':events,'limitations':['Selected labour releases only; not a complete Australian calendar.','Release pages alone do not establish a complete point-in-time calendar or all relevant news.']}
 output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return {'events':len(events),'decision':result['decision']}
if __name__=='__main__':print(json.dumps(ingest(),indent=2))
