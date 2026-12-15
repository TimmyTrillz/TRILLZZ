#!/usr/bin/env python3
"""Cache official monthly ABS retail releases; not a complete news calendar."""
import hashlib,html,json,re,sys,urllib.request
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
BASE='https://www.abs.gov.au/statistics/industry/retail-and-wholesale-trade/retail-trade-australia/'
MONTHS=('jan','feb','mar','apr','may','jun','jul','aug','sep','oct','nov','dec')
PERIODS=['dec-2019']+[f'{m}-2020' for m in MONTHS]+[f'{m}-2021' for m in MONTHS[:-1]]
def run(fetch=False):
 folder=ROOT/'data/calendar/raw/abs-retail';folder.mkdir(parents=True,exist_ok=True);events=[];failures=[]
 for key in PERIODS:
  url=BASE+key;path=folder/(key+'.html')
  try:
   if fetch and not path.exists():
    with urllib.request.urlopen(url,timeout=30) as r:raw=r.read(3_000_001)
    if len(raw)>3_000_000:raise ValueError('response exceeds size limit')
    path.write_bytes(raw)
   if not path.exists():raise ValueError('page not cached')
   raw=path.read_bytes();body=raw.decode('utf-8');title=re.search(r'<meta property="og:title" content="([^"]+)"',body)
   period=datetime.strptime(key,'%b-%Y').strftime('%B %Y')
   if not title or 'Retail Trade, Australia' not in html.unescape(title.group(1)) or period not in html.unescape(title.group(1)):raise ValueError('unexpected reference-period title')
   found=re.findall(r'Release date and time</div>\s*<div class="field__item">([^<]+)</div>',body)
   if len(found)!=1:raise ValueError(f'expected one release time, got {len(found)}')
   text=html.unescape(found[0]).strip();m=re.fullmatch(r'(\d{2}/\d{2}/\d{4})\s+(\d{1,2}:\d{2})(am|pm)\s+(AEST|AEDT)',text,re.I)
   if not m:raise ValueError('unrecognized release time: '+text)
   local=datetime.strptime(m.group(1)+' '+m.group(2)+m.group(3),'%d/%m/%Y %I:%M%p').replace(tzinfo=ZoneInfo('Australia/Sydney'))
   if local.tzname()!=m.group(4).upper():raise ValueError('source timezone abbreviation mismatch')
   events.append({'reference_period':period,'event':'Retail Trade, Australia','currency':'AUD','timestamp_utc':local.astimezone(timezone.utc).isoformat().replace('+00:00','Z'),'source':url,'source_sha256':hashlib.sha256(raw).hexdigest(),'source_time':text})
  except (ValueError,OSError,UnicodeError) as exc:failures.append({'reference_period':key,'reason':str(exc)})
 out=ROOT/'data/calendar/official/abs-retail-2020-2021.json';out.parent.mkdir(parents=True,exist_ok=True)
 result={'decision':'PARTIAL_OFFICIAL_ABS_RETAIL_ONLY','events':events,'failures':failures,'limitations':['Only monthly retail releases; preliminary releases and other AUD/USD news are missing.','Retrospective pages do not establish point-in-time schedule availability.','No completeness or funded-account validation is implied.']}
 out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return {'decision':result['decision'],'events':len(events),'failures':failures}
if __name__=='__main__':print(json.dumps(run('--fetch' in sys.argv),indent=2))
