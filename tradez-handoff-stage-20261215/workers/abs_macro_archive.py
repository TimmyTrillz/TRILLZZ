#!/usr/bin/env python3
"""Cache official ABS CPI and GDP release pages; partial news evidence only."""
import hashlib,html,json,re,sys,urllib.request
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
GROUPS={
 'cpi':('https://www.abs.gov.au/statistics/economy/price-indexes-and-inflation/consumer-price-index-australia/','Consumer Price Index, Australia'),
 'gdp':('https://www.abs.gov.au/statistics/economy/national-accounts/australian-national-accounts-national-income-expenditure-and-product/','Australian National Accounts: National Income, Expenditure and Product')}
PERIODS=['dec-2019']+[f'{m}-2020' for m in ('mar','jun','sep','dec')]+[f'{m}-2021' for m in ('mar','jun','sep')]
def run(fetch=False):
 events=[]; failures=[]
 for kind,(base,title_prefix) in GROUPS.items():
  folder=ROOT/'data/calendar/raw'/('abs-'+kind);folder.mkdir(parents=True,exist_ok=True)
  for key in PERIODS:
   url=base+key;path=folder/(key+'.html')
   try:
    if fetch and not path.exists():
     with urllib.request.urlopen(url,timeout=30) as response:raw=response.read(3_000_001)
     if len(raw)>3_000_000:raise ValueError('response exceeds size limit')
     path.write_bytes(raw)
    if not path.exists():raise ValueError('page not cached')
    raw=path.read_bytes();body=raw.decode('utf-8');title=re.search(r'<meta property="og:title" content="([^"]+)"',body)
    period=datetime.strptime(key,'%b-%Y').strftime('%B %Y')
    if not title or title_prefix not in html.unescape(title.group(1)) or period not in html.unescape(title.group(1)):raise ValueError('unexpected reference-period title')
    found=re.findall(r'Release date and time</div>\s*<div class="field__item">([^<]+)</div>',body)
    if len(found)!=1:raise ValueError(f'expected one release time, got {len(found)}')
    text=html.unescape(found[0]).strip();m=re.fullmatch(r'(\d{2}/\d{2}/\d{4})\s+(\d{1,2}:\d{2})(am|pm)\s+(AEST|AEDT)',text,re.I)
    if not m:raise ValueError('unrecognized release time: '+text)
    local=datetime.strptime(m.group(1)+' '+m.group(2)+m.group(3),'%d/%m/%Y %I:%M%p').replace(tzinfo=ZoneInfo('Australia/Sydney'))
    if local.tzname()!=m.group(4).upper():raise ValueError('source timezone abbreviation mismatch')
    events.append({'category':kind,'reference_period':period,'event':title_prefix,'currency':'AUD','timestamp_utc':local.astimezone(timezone.utc).isoformat().replace('+00:00','Z'),'source':url,'source_sha256':hashlib.sha256(raw).hexdigest(),'source_time':text})
   except (ValueError,OSError,UnicodeError) as exc:failures.append({'category':kind,'reference_period':key,'reason':str(exc)})
 out=ROOT/'data/calendar/official/abs-cpi-gdp-2020-2021.json';out.parent.mkdir(parents=True,exist_ok=True)
 result={'decision':'PARTIAL_OFFICIAL_ABS_CPI_GDP_ONLY','events':events,'failures':failures,'limitations':['Only selected quarterly CPI and GDP releases; other Australian and US news is missing.','Retrospective release pages do not establish point-in-time schedule availability.','Data completeness and news policy remain unvalidated.']}
 out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return {'decision':result['decision'],'events':len(events),'failures':failures}
if __name__=='__main__':print(json.dumps(run('--fetch' in sys.argv),indent=2))
