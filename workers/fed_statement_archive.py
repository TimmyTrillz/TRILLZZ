#!/usr/bin/env python3
"""Collect official FOMC statement pages, including unscheduled statements."""
import hashlib,html,json,re,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'data/calendar/raw/fed-statements'
def run(fetch=False):
 events=[];failures=[];expected=[]
 for year in (2020,2021):
  index=FOLDER/f'index-{year}.html'
  if not index.exists():failures.append({'year':year,'reason':'missing official index'});continue
  body=index.read_text(encoding='utf-8')
  links=re.findall(r'href="(/newsevents/pressreleases/monetary\d{8}[a-z]\.htm)"[^>]*>\s*<em>Federal Reserve issues FOMC statement</em>',body,re.I)
  for link in dict.fromkeys(links):
   name=link.rsplit('/',1)[-1];expected.append(name);file=FOLDER/name;url='https://www.federalreserve.gov'+link
   try:
    if fetch and not file.exists():
     result=subprocess.run(['powershell','-NoProfile','-Command',f"Invoke-WebRequest -UseBasicParsing -Uri '{url}' -OutFile '{file}'"],capture_output=True,text=True,timeout=35)
     if result.returncode:raise ValueError('download failed: '+(result.stderr or result.stdout)[-200:])
    if not file.exists():raise ValueError('statement page not cached')
    raw=file.read_bytes();text=html.unescape(raw.decode('utf-8'));stamp=re.search(r'For release at\s+(\d{1,2}:\d{2})\s*([ap])\.m\.\s+(EST|EDT)',text,re.I)
    if not stamp:raise ValueError('official release time not identified')
    date=datetime.strptime(name[8:16],'%Y%m%d');local=datetime.strptime(date.strftime('%Y-%m-%d')+' '+stamp.group(1)+stamp.group(2)+'m','%Y-%m-%d %I:%M%p').replace(tzinfo=ZoneInfo('America/New_York'))
    if local.tzname()!=stamp.group(3).upper():raise ValueError('timezone abbreviation mismatch')
    events.append({'event':'FOMC statement','currency':'USD','timestamp_utc':local.astimezone(timezone.utc).isoformat().replace('+00:00','Z'),'source':url,'source_sha256':hashlib.sha256(raw).hexdigest()})
   except (ValueError,OSError,UnicodeError,subprocess.TimeoutExpired) as exc:failures.append({'source':url,'reason':str(exc)})
 result={'decision':'PARTIAL_OFFICIAL_FOMC_STATEMENTS_ONLY','events':events,'failures':failures,'expected_statements':len(expected),'limitations':['Only press-index entries labelled FOMC statements; other Fed releases and all other economic news are missing.','Release notices do not prove the historic point-in-time schedule available to a strategy.']}
 out=ROOT/'data/calendar/official/fed-statements-2020-2021.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return {'decision':result['decision'],'events':len(events),'expected':len(expected),'failures':failures}
if __name__=='__main__':print(json.dumps(run('--fetch' in sys.argv),indent=2))
