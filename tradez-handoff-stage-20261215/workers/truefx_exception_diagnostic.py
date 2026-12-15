#!/usr/bin/env python3
"""Trace December 2025 source disagreements to original EV bars and TrueFX ticks."""
import csv,gzip,hashlib,io,json,zipfile
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return h.hexdigest()
def run():
 raw=ROOT/'data/evtradelabs/inbox/AUDUSD/M15/2025.json.gz';archive=ROOT/'data/truefx/inbox/AUDUSD-2025-12.zip';evproof=json.loads((ROOT/'evidence/ev-canonical/AUDUSD_2025.json').read_text());tfproof=json.loads((ROOT/'evidence/truefx-data-ingest/AUDUSD_AUDUSD-2025-12.json').read_text());reportfile=ROOT/'evidence/research-candidates/TRZ-TRUEFX-OVERLAP-FADE-2025-001/report.json';report=json.loads(reportfile.read_text())
 if sha(raw)!=evproof['source_sha256'] or sha(archive)!=tfproof['source_sha256'] or sha(archive)!=report['truefx_archive_sha256']:raise ValueError('source hash mismatch')
 exceptions=[x for x in report['records'] if x['signal_decision']!='SIGNAL_MATCH'];wanted={datetime.fromisoformat(x['entry_utc'])+timedelta(minutes=15*j) for x in exceptions for j in range(-5,5)};ev={}
 with gzip.open(raw,'rt',encoding='utf-8') as f:
  for row in json.load(f):
   t=datetime.fromtimestamp(row['ts'],tz=timezone.utc)
   if t in wanted:ev[t]={'open':str(row['o']),'high':str(row['h']),'low':str(row['l']),'close':str(row['c'])}
 ticks={}
 with zipfile.ZipFile(archive) as z:
  names=[x for x in z.namelist() if x.lower().endswith('.csv')]
  if len(names)!=1:raise ValueError('archive layout')
  with io.TextIOWrapper(z.open(names[0]),encoding='utf-8',newline='') as f:
   for row in csv.reader(f):
    if len(row)!=4 or row[0].strip().replace('/','')!='AUDUSD':raise ValueError('unexpected tick')
    t=datetime.strptime(row[1].strip(),'%Y%m%d %H:%M:%S.%f').replace(tzinfo=timezone.utc);key=t.replace(minute=t.minute//15*15,second=0,microsecond=0)
    if key not in wanted:continue
    bid=Decimal(row[2]);ask=Decimal(row[3])
    if not bid.is_finite() or not ask.is_finite() or bid<=0 or ask<bid:raise ValueError('invalid quote')
    a=ticks.setdefault(key,{'open':str(bid),'high':bid,'low':bid,'close':bid,'first':t,'last':t,'count':0,'max_internal_gap_seconds':0.0})
    if t<a['last']:raise ValueError('tick ordering')
    a['max_internal_gap_seconds']=max(a['max_internal_gap_seconds'],(t-a['last']).total_seconds());a['last']=t;a['high']=max(a['high'],bid);a['low']=min(a['low'],bid);a['close']=bid;a['count']+=1
 rows=[]
 for key in sorted(wanted):
  v=ticks.get(key);q={k:(x.isoformat() if isinstance(x,datetime) else str(x) if isinstance(x,Decimal) else x) for k,x in v.items()} if v else None
  rows.append({'bar_utc':key.isoformat(),'ev_raw_bid':ev.get(key),'truefx_raw_ticks':q})
 details=[]
 for exception in exceptions:
  t=datetime.fromisoformat(exception['entry_utc']);prior=[t-timedelta(minutes=15*j) for j in (5,4,3,2)];trigger=t-timedelta(minutes=15);item={'entry_utc':exception['entry_utc'],'decision':exception['signal_decision']}
  if all(x in ev for x in prior+[trigger]):item['ev_prior_low']=str(min(Decimal(ev[x]['low']) for x in prior));item['ev_trigger_low']=ev[trigger]['low'];item['ev_trigger_close']=ev[trigger]['close']
  if all(x in ticks for x in prior+[trigger]):item['truefx_prior_low']=str(min(ticks[x]['low'] for x in prior));item['truefx_trigger_low']=str(ticks[trigger]['low']);item['truefx_trigger_close']=str(ticks[trigger]['close'])
  item['missing_ev_bars']=[x.isoformat() for x in sorted(wanted) if x.date()==t.date() and x not in ev];item['missing_truefx_bars']=[x.isoformat() for x in sorted(wanted) if x.date()==t.date() and x not in ticks];details.append(item)
 result={'decision':'SOURCE_EXCEPTION_DIAGNOSTIC_NOT_VALIDATION','ev_raw_sha256':sha(raw),'truefx_sha256':sha(archive),'comparison_report_sha256':sha(reportfile),'engine_sha256':sha(Path(__file__)),'exceptions':exceptions,'exception_details':details,'bars':rows,'limitations':['Raw EV M15 bars are not tick-level quotes.','Observed quote absence does not establish a market closure.','Feed differences and incomplete within-bar tick coverage do not establish which provider is correct.','TrueFX source identity, tick completeness and broker parity remain unverified.']}
 out=reportfile.parent/'exception-diagnostic.json';out.write_text(json.dumps(result,indent=2)+'\n');return {'decision':result['decision'],'exceptions':len(exceptions),'bars':len(rows),'bars_without_ev':sum(x['ev_raw_bid'] is None for x in rows),'bars_without_truefx':sum(x['truefx_raw_ticks'] is None for x in rows)}
if __name__=='__main__':print(json.dumps(run(),indent=2))
