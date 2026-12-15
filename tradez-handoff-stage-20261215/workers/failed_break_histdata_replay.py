#!/usr/bin/env python3
"""Compare EV-signalled timed trades with source-separated HistData bid/ask."""
import csv,hashlib,io,json,zipfile
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path
import tick_execution
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def independent(ticks,start,end,side):
 opened=None;previous=None;last=None;pip=Decimal('0.0001');slip=Decimal('0.8')*pip
 for item in ticks:
  t=datetime.fromisoformat(item['timestamp_utc']);bid=Decimal(item['bid']);ask=Decimal(item['ask'])
  if last is not None and t<last:raise ValueError('out-of-order ticks')
  last=t
  if not bid.is_finite() or not ask.is_finite() or bid<=0 or ask<bid:raise ValueError('invalid quote')
  if t<start:continue
  if opened is None:
   if t>end or (t-start).total_seconds()>60:raise ValueError('no timely entry')
   opened=ask+slip if side=='long' else bid-slip;opened_time=t
  elif (t-previous).total_seconds()>60:raise ValueError('quote gap during open position')
  previous=t
  if t>=end:
   closed=bid-slip if side=='long' else ask+slip;net=(closed-opened)/pip*(1 if side=='long' else -1)-Decimal('1.2')
   return {'entry_utc':opened_time.isoformat(),'exit_utc':t.isoformat(),'side':side,'entry':str(opened),'exit':str(closed),'exit_reason':'time','net_pips':str(net)}
 raise ValueError('missing timely exit')
def run():
 base=ROOT/'evidence/research-candidates/TRZ-FAILED-BREAK-DEV-001';report=json.loads((base/'report.json').read_text());proof=json.loads((base/'independent-replay.json').read_text());ledger=base/'development-ledger.json';archive=ROOT/'data/histdata/inbox/HISTDATA_COM_ASCII_AUDUSD_T_202012.zip';source_proof=json.loads((ROOT/'evidence/histdata-data-ingest/AUDUSD_HISTDATA_COM_ASCII_AUDUSD_T_202012.json').read_text())
 spec=ROOT/'config/failed_break_fade_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv'
 if report['ledger_sha256']!=sha(ledger) or report['spec_sha256']!=sha(spec) or report['data_sha256']!=sha(data) or report['engine_sha256']!=sha(ROOT/'workers/failed_break_dev.py') or proof.get('replay_engine_sha256')!=sha(ROOT/'workers/failed_break_independent.py') or proof.get('report_sha256')!=sha(base/'report.json') or proof.get('decision')!='REPLAY_MATCH' or source_proof['source_sha256']!=sha(archive):raise ValueError('stale source or candidate proof')
 events=[x for x in json.loads(ledger.read_text()) if x['entry_utc'].startswith('2020-12-')];windows=[]
 for event in events:
  start=tick_execution.instant(event['entry_utc']);end=tick_execution.instant(event['exit_utc']);windows.append({'bar':event,'start':start,'end':end,'ticks':[]})
 with zipfile.ZipFile(archive) as z:
  names=[n for n in z.namelist() if n.lower().endswith('.csv')]
  if len(names)!=1:raise ValueError('unexpected archive')
  with io.TextIOWrapper(z.open(names[0]),encoding='utf-8',newline='') as f:
   for row in csv.reader(f):
    if len(row)!=4:raise ValueError('invalid quote row')
    t=(datetime.strptime(row[0].strip(),'%Y%m%d %H%M%S%f')+timedelta(hours=5)).replace(tzinfo=timezone.utc)
    for w in windows:
     if w['start']<=t<=w['end']+timedelta(seconds=60):w['ticks'].append({'timestamp_utc':t.isoformat(),'bid':row[1],'ask':row[2]})
 results=[]
 for w in windows:
  order={'entry_utc':w['start'].isoformat(),'deadline_utc':w['end'].isoformat(),'side':w['bar']['side'],'pip_size':0.0001,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2,'stop_pips':None,'target_pips':None,'max_gap_seconds':60}
  try:
   primary=tick_execution.simulate(w['ticks'],order);other=independent(w['ticks'],w['start'],w['end'],w['bar']['side']);match=all(primary[k]==other[k] for k in other)
   results.append({'signal_entry_utc':w['bar']['entry_utc'],'quote_count':len(w['ticks']),'bar_net_pips':w['bar']['net_pips'],'tick_net_pips':primary['net_pips'],'decision':'REPLAY_MATCH' if match else 'REPLAY_MISMATCH','primary':primary,'independent':other})
  except ValueError as exc:results.append({'signal_entry_utc':w['bar']['entry_utc'],'decision':'BLOCKED','reason':str(exc)})
 record={'decision':'CROSS_SOURCE_RESEARCH_ONLY_NO_GO','candidate_id':report['candidate_id'],'tick_source':'HistData generic ASCII AUDUSD December 2020; fixed EST converted to UTC','tick_archive_sha256':sha(archive),'spec_sha256':report['spec_sha256'],'source_data_sha256':sha(data),'bar_ledger_sha256':sha(ledger),'bar_report_sha256':sha(base/'report.json'),'bar_replay_sha256':sha(base/'independent-replay.json'),'primary_engine_sha256':sha(ROOT/'workers/tick_execution.py'),'replay_engine_sha256':sha(Path(__file__)),'results':results,'limitations':['Signals generated from EV bars, not regenerated independently on HistData.','HistData upstream liquidity provenance and independence from the bar source are not established.','Tick quotes are indicative and fills use hypothetical costs and unlimited liquidity.','December windows only; not a fresh holdout, complete data, or funded-account validation.']}
 out=base/'histdata-time-replay.json';out.write_text(json.dumps(record,indent=2)+'\n');return {'decision':record['decision'],'windows':len(results),'matched':sum(x['decision']=='REPLAY_MATCH' for x in results),'blocked':sum(x['decision']=='BLOCKED' for x in results),'mismatched':sum(x['decision']=='REPLAY_MISMATCH' for x in results)}
if __name__=='__main__':print(json.dumps(run(),indent=2))
