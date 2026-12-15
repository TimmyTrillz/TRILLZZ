#!/usr/bin/env python3
"""Archive RBA decision dates for source review, without asserting release times."""
import hashlib,html,json,re,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
def run(year):
 if year not in (2020,2021):raise ValueError('unapproved year')
 url=f'https://www.rba.gov.au/monetary-policy/int-rate-decisions/{year}/index.html'
 folder=ROOT/'data'/'calendar'/'raw'/'rba';folder.mkdir(parents=True,exist_ok=True);raw=folder/f'decisions-{year}.html'
 if not raw.exists():
  p=subprocess.run(['powershell','-NoProfile','-Command',f"Invoke-WebRequest -UseBasicParsing -Uri '{url}' -OutFile '{raw}'"],capture_output=True,text=True,timeout=45)
  if p.returncode:raise RuntimeError((p.stderr or p.stdout)[-500:])
 data=raw.read_bytes();body=html.unescape(re.sub(r'<[^>]+>',' ',data.decode('utf-8',errors='replace')))
 dates=[]
 for match in re.finditer(rf'\b(\d{{1,2}})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+{year}\b',body,re.I):
  date=datetime.strptime(match.group(0),'%d %B %Y').date().isoformat()
  if date not in dates:dates.append(date)
 if not dates:raise ValueError('no decision dates found')
 anchors=[]
 if year==2020:
  for day in ('2020-03-19','2020-11-03'):
   if day not in dates:raise ValueError('official anchor missing from index')
   instant=datetime.fromisoformat(day+'T14:30:00').replace(tzinfo=ZoneInfo('Australia/Sydney')).astimezone(timezone.utc)
   anchors.append({'date_sydney':day,'timestamp_utc':instant.isoformat(),'event':'RBA policy announcement','verification_source':'https://www.rba.gov.au/publications/rdp/2022/2022-02/event-study-of-announcement-effects.html'})
 record={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'OFFICIAL_DATE_INVENTORY_PARTIAL_TIME_ANCHORS','source':url,'source_sha256':hashlib.sha256(data).hexdigest(),'decision_dates':sorted(dates),'verified_release_anchors':anchors,'limitations':['Dates alone do not establish a point-in-time news calendar.','Only explicitly listed anchors have independent release-time corroboration.','RBA decisions are only one AUD event type.']}
 target=ROOT/'evidence'/'calendar-quality'/f'rba-decisions-{year}.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8');return record
def compile_policy_inventory():
 events=[];sources=[]
 for year in (2020,2021):
  record=run(year);path=ROOT/'data'/'calendar'/'raw'/'rba'/f'decisions-{year}.html'
  text=html.unescape(re.sub(r'<[^>]+>',' ',path.read_text(encoding='utf-8',errors='replace')))
  if not re.search(r'decision\s+at\s+2\.30\s*pm\s+after\s+each',text,re.I):raise ValueError('official announcement-time statement missing')
  sources.append({'url':record['source'],'sha256':record['source_sha256']})
  links={}
  for url,date in re.findall(r'href="(/media-releases/\d{4}/mr-\d{2}-\d+\.html)"[^>]*>\s*(\d{1,2}\s+\w+\s+\d{4})\s*</a>',path.read_text(encoding='utf-8'),re.I):
   links[datetime.strptime(date,'%d %B %Y').date().isoformat()]='https://www.rba.gov.au'+url
  for day in record['decision_dates']:
   if day not in links:raise ValueError('no unique official release link for '+day)
   utc=datetime.fromisoformat(day+'T14:30:00').replace(tzinfo=ZoneInfo('Australia/Sydney')).astimezone(timezone.utc)
   events.append({'currency':'AUD','event':'RBA policy decision','date_sydney':day,'timestamp_utc':utc.isoformat().replace('+00:00','Z'),'time_basis':'RBA index says 2:30 pm after each meeting; Sydney timezone inferred; individual releases not all independently verified','source':record['source'],'source_sha256':record['source_sha256'],'release_page':links[day],'release_page_cached_or_verified':False})
 result={'decision':'PARTIAL_RBA_POLICY_INVENTORY_NOT_COMPLETE_CALENDAR','sources':sources,'events':events,'limitations':['No proof of historic point-in-time schedule availability.','Other AUD event categories and unscheduled releases are not covered.','Index-based time assumptions require release-level validation; do not use to pass news gate.']}
 out=ROOT/'data/calendar/official/rba-policy-inventory-2020-2021.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
 return {'decision':result['decision'],'events':len(events)}
if __name__=='__main__':print(json.dumps(run(int(sys.argv[1])),indent=2))
