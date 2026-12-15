#!/usr/bin/env python3
"""Normalize captured BEA scheduled releases; not proof of actual release times."""
import hashlib,json,re
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
SOURCE='https://apps.bea.gov/scb/issues/2020/12-december/1220-news-releases-2021.htm'
def ingest():
    path=ROOT/'data/calendar/raw/bea-2021-web-extract.json'; captured=json.loads(path.read_text(encoding='utf-8'))
    if captured['source']!=SOURCE: raise ValueError('unexpected schedule source')
    events=[]
    for line in captured['lines']:
        if ' | ' in line:
            title,date=line.rsplit(' | ',1);day=datetime.strptime(date+' 2021','%B %d %Y')
            events.append({'event':title.strip(),'date':day.date().isoformat(),'time_et':'08:30','time_source':'default from schedule'})
        else:
            match=re.fullmatch(r'(\d{1,2}):(\d{2})\s*([ap])\.m\.',line.strip(),re.I)
            if not match or not events: raise ValueError('unknown schedule line: '+line)
            hour=int(match.group(1))%12+(12 if match.group(3).lower()=='p' else 0)
            events[-1]['time_et']=f'{hour:02d}:{int(match.group(2)):02d}';events[-1]['time_source']='explicit exception from schedule'
    if len(events)<50 or sum(x['time_source'].startswith('explicit') for x in events)!=6: raise ValueError('incomplete schedule or missing exceptions')
    for event in events:
        local=datetime.fromisoformat(event['date']+'T'+event['time_et']).replace(tzinfo=ZoneInfo('America/New_York'))
        event.update({'timestamp_utc':local.astimezone(timezone.utc).isoformat().replace('+00:00','Z'),'timestamp_et':local.isoformat(),'currency':'USD','source':SOURCE})
    out=ROOT/'data/calendar/official/bea-schedule-2021.json';out.parent.mkdir(parents=True,exist_ok=True)
    result={'decision':'PARTIAL_OFFICIAL_BEA_SCHEDULE_RESEARCH_ONLY','source':SOURCE,'source_last_updated':'2021-02-09','input_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'events':events,'limitations':['Extracted from web-rendered text, not downloaded raw HTML.','Scheduled releases can be changed; the schedule is not proof of actual release timestamps.','This is only part of US news and does not cover Australia.']}
    out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return {'events':len(events),'explicit_time_exceptions':6,'decision':result['decision']}
if __name__=='__main__':print(json.dumps(ingest(),indent=2))
