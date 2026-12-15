#!/usr/bin/env python3
"""Retain BEA's 2020 planned release dates without guessing UTC times."""
import hashlib,json,re
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE='https://apps.bea.gov/scb/issues/2019/12-december/1219-news-releases-2020.htm'
def ingest():
 path=ROOT/'data/calendar/raw/bea-2020-web-extract.json';data=json.loads(path.read_text(encoding='utf-8'))
 if data['source']!=SOURCE: raise ValueError('unexpected source')
 events=[];part=[]
 for text in data['lines']:
  if ' | ' in text:
   title,day=text.rsplit(' | ',1);title=' '.join([*part,title]).strip();part=[]
   date=datetime.strptime(day+' 2020','%B %d %Y').date().isoformat()
   events.append({'date':date,'event':title,'currency':'USD','timestamp_utc':None,'time_text':'08:30 Eastern Standard Time (source default)','source':SOURCE})
  elif re.fullmatch(r'\d{1,2}:\d{2}\s*[ap]\.m\.',text.strip(),re.I):
   if part or not events:raise ValueError('unexpected time exception')
   events[-1]['time_text']=text.strip()+' (explicit exception; timezone unverified)'
  else: part.append(text)
 if part or len(events)<50:raise ValueError('unparsed or incomplete source excerpt')
 result={'decision':'PARTIAL_BEA_2020_DATES_TIME_UNRESOLVED','source':SOURCE,'input_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'events':events,'limitations':['Source labels default time Eastern Standard Time even for summer dates; individual contemporaneous releases show EDT. No UTC time is inferred.','Scheduled dates may have changed and do not establish actual release time.','Other US and Australian news are absent.']}
 out=ROOT/'data/calendar/official/bea-schedule-2020-dates.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return {'events':len(events),'decision':result['decision']}
if __name__=='__main__':print(json.dumps(ingest(),indent=2))
