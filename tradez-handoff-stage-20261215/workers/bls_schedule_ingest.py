#!/usr/bin/env python3
"""Normalize a captured official BLS schedule excerpt, not a complete news calendar."""
import hashlib,json,re,sys
from datetime import datetime,timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
def ingest(year):
    if year not in (2020,2021): raise ValueError('unsupported captured schedule year')
    source=ROOT/'data'/'calendar'/'raw'/f'bls-{year}-web-extract.json'
    captured=json.loads(source.read_text(encoding='utf-8'))
    if captured['source']!=f'https://www.bls.gov/schedule/{year}/home.htm': raise ValueError('unexpected source')
    events=[]
    for line in captured['lines']:
        cleaned=re.sub(r'\s*\|\s*',' ',line)
        m=re.fullmatch(r'(Monday|Tuesday|Wednesday|Thursday|Friday),\s+([A-Za-z]+ \d{1,2}, \d{4})\s+(\d{1,2}:\d{2} [AP]M)\s+(.+)',cleaned)
        if not m: raise ValueError('unparsed schedule row: '+line)
        local=datetime.strptime(m.group(2)+' '+m.group(3),'%B %d, %Y %I:%M %p').replace(tzinfo=ZoneInfo('America/New_York'))
        if local.year!=year or local.strftime('%A')!=m.group(1): raise ValueError('date or weekday mismatch: '+line)
        events.append({'timestamp_utc':local.astimezone(timezone.utc).isoformat().replace('+00:00','Z'),'timestamp_et':local.isoformat(),'event':m.group(4),'currency':'USD','source':captured['source']})
    if len(events)<100 or len({x['timestamp_et'][:7] for x in events})!=12: raise ValueError('schedule capture appears incomplete')
    out=ROOT/'data'/'calendar'/'official'/f'bls-schedule-{year}.json';out.parent.mkdir(parents=True,exist_ok=True)
    result={'decision':'PARTIAL_OFFICIAL_BLS_SCHEDULE_RESEARCH_ONLY','source':captured['source'],'input_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'events':events,'limitations':['Schedule text was retrieved through a web rendering service, not downloaded as raw BLS HTML.','A retrospective published schedule does not prove what was known ahead of each event or that every release occurred as scheduled.','BLS events are only a subset of USD news; Australian and other US sources are absent.']}
    out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return {'year':year,'events':len(events),'first':events[0],'last':events[-1],'decision':result['decision']}
if __name__=='__main__':print(json.dumps(ingest(int(sys.argv[1])),indent=2))
