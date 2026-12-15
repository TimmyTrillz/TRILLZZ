#!/usr/bin/env python3
"""Cache and parse ABS monthly Labour Force release pages for research provenance."""
import hashlib,html,json,re,sys,urllib.request
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
BASE='https://www.abs.gov.au/statistics/labour/employment-and-unemployment/labour-force-australia/'
MONTHS=('jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec')
def run(fetch=False):
 folder=ROOT/'data/calendar/raw/abs-labour';folder.mkdir(parents=True,exist_ok=True);events=[];failures=[]
 for year in (2020,2021):
  for month in MONTHS:
   key=f'{month}-{year}';url=BASE+key;path=folder/(key+'.html')
   try:
    if fetch and not path.exists():
     with urllib.request.urlopen(url,timeout=30) as response: raw=response.read(2_000_001)
     if len(raw)>2_000_000:raise ValueError('response exceeds size limit')
     path.write_bytes(raw)
    if not path.exists():raise ValueError('page not cached')
    raw=path.read_bytes();body=raw.decode('utf-8');title=re.search(r'<meta property="og:title" content="([^"]+)"',body)
    expected=datetime.strptime(key,'%b-%Y').strftime('%B %Y')
    if not title or 'Labour Force, Australia, '+expected not in html.unescape(title.group(1)):raise ValueError('unexpected reference-period title')
    found=re.findall(r'Release date and time</div>\s*<div class="field__item">([^<]+)</div>',body)
    if len(found)!=1:raise ValueError(f'expected one release time, got {len(found)}')
    text=html.unescape(found[0]).strip();match=re.fullmatch(r'(\d{2}/\d{2}/\d{4})\s+(\d{1,2}:\d{2})(am|pm)\s+(AEST|AEDT)',text,re.I)
    if not match:raise ValueError('unrecognized time: '+text)
    local=datetime.strptime(match.group(1)+' '+match.group(2)+match.group(3),'%d/%m/%Y %I:%M%p').replace(tzinfo=ZoneInfo('Australia/Sydney'))
    if local.tzname()!=match.group(4).upper():raise ValueError('source abbreviation disagrees with Sydney timezone')
    events.append({'reference_period':expected,'event':'Labour Force, Australia','currency':'AUD','timestamp_utc':local.astimezone(timezone.utc).isoformat().replace('+00:00','Z'),'source':url,'source_sha256':hashlib.sha256(raw).hexdigest(),'source_time':text})
   except (ValueError,OSError,UnicodeError) as exc:failures.append({'reference_period':key,'reason':str(exc)})
 out=ROOT/'data/calendar/official/abs-labour-2020-2021.json';out.parent.mkdir(parents=True,exist_ok=True)
 result={'decision':'PARTIAL_OFFICIAL_ABS_LABOUR_ONLY','events':events,'failures':failures,'limitations':['Only monthly ABS Labour Force releases; other Australian and US news is missing.','Publication pages are retrospective and do not prove point-in-time availability.','Timestamp does not demonstrate actual execution or complete news coverage.']}
 out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return {'decision':result['decision'],'events':len(events),'failures':failures}
if __name__=='__main__':print(json.dumps(run('--fetch' in sys.argv),indent=2))
