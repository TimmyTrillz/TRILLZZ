#!/usr/bin/env python3
"""Cross-source tick execution probe for existing EV signals; not validation."""
import csv,hashlib,io,json,zipfile
from datetime import datetime,timedelta,timezone
from pathlib import Path
import tick_execution
ROOT=Path(__file__).resolve().parents[1]
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def run():
 specfile=ROOT/'queue/research-specs/TRZ-HOLD4-001.json';spec=json.loads(specfile.read_text())
 spec_hash=sha(specfile);folder=ROOT/'evidence/research-candidates'/spec['candidate_id']/spec_hash
 report=json.loads((folder/'report.json').read_text());replay=json.loads((folder/'independent-replay.json').read_text())
 if report['spec_sha256']!=spec_hash or replay.get('decision')!='REPLAY_MATCH' or replay.get('spec_sha256')!=spec_hash:raise ValueError('missing matching bar replay')
 if report.get('engine_sha256')!=sha(ROOT/'workers/research_engine.py') or replay.get('replay_engine_sha256')!=sha(ROOT/'workers/independent_replay.py'):raise ValueError('bar or replay code changed since run')
 if report['results']['is']['ledger_sha256']!=sha(folder/'is-ledger.json'):raise ValueError('bar ledger hash mismatch')
 entries=json.loads((folder/'is-ledger.json').read_text());starts=[r for r in entries if r['entry_utc'].startswith('2020-12-')]
 if not starts:raise ValueError('no candidate entries during tick archive month')
 windows=[]
 for trade in starts:
  start=tick_execution.instant(trade['entry_utc']);deadline=start+timedelta(minutes=15*spec['max_hold_bars'])
  windows.append({'entry':trade,'start':start,'deadline':deadline,'ticks':[]})
 archive=ROOT/'data/histdata/inbox/HISTDATA_COM_ASCII_AUDUSD_T_202012.zip';proof=ROOT/'evidence/histdata-data-ingest/AUDUSD_HISTDATA_COM_ASCII_AUDUSD_T_202012.json'
 data_hash=sha(archive)
 if json.loads(proof.read_text())['source_sha256']!=data_hash:raise ValueError('tick archive hash mismatch')
 with zipfile.ZipFile(archive) as z:
  names=[n for n in z.namelist() if n.lower().endswith('.csv')]
  if len(names)!=1:raise ValueError('unexpected tick archive layout')
  with io.TextIOWrapper(z.open(names[0]),encoding='utf-8',newline='') as handle:
   for row in csv.reader(handle):
    if len(row)!=4:raise ValueError('unexpected tick row')
    local=datetime.strptime(row[0].strip(),'%Y%m%d %H%M%S%f');stamp=(local+timedelta(hours=5)).replace(tzinfo=timezone.utc)
    for w in windows:
     if w['start']<=stamp<=w['deadline']+timedelta(seconds=60):w['ticks'].append({'timestamp_utc':stamp.isoformat(),'bid':row[1],'ask':row[2]})
 results=[]
 for w in windows:
  order={'entry_utc':w['start'].isoformat(),'deadline_utc':w['deadline'].isoformat(),'side':w['entry']['side'],'pip_size':spec['pip_size'],'slippage_pips_each_fill':spec['slippage_pips_each_fill'],'commission_pips_round_trip':spec['commission_pips_round_trip'],'stop_pips':spec['stop_pips'],'target_pips':spec['target_pips'],'max_gap_seconds':60}
  try:results.append({'signal_entry_utc':w['entry']['entry_utc'],'tick_count':len(w['ticks']),'result':tick_execution.simulate(w['ticks'],order)})
  except ValueError as exc:results.append({'signal_entry_utc':w['entry']['entry_utc'],'tick_count':len(w['ticks']),'decision':'BLOCKED','reason':str(exc)})
 out=ROOT/'evidence/tick-replay'/spec['candidate_id'];out.mkdir(parents=True,exist_ok=True)
 result={'decision':'CROSS_SOURCE_TICK_PROBE_RESEARCH_ONLY','candidate_id':spec['candidate_id'],'spec_sha256':spec_hash,'tick_source':'HistData Generic ASCII, fixed EST converted to UTC','tick_archive_sha256':data_hash,'bar_ledger_sha256':sha(folder/'is-ledger.json'),'tick_engine_sha256':sha(ROOT/'workers/tick_execution.py'),'probe_sha256':sha(Path(__file__)),'results':results,'limitations':['Signals came from EV bars and were not independently regenerated from HistData.','Only the month of December 2020 is tested; no multi-year or OOS validation.','Tick fills assume unlimited liquidity and fixed hypothetical slippage and commissions.','An absent quote or maximum gap does not establish the market was closed.','Does not address the 24 December 22:30 gap, news, or funded account compliance.']}
 (out/'histdata-dec2020-probe.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
 return {'decision':result['decision'],'windows':len(results),'completed':sum('result' in r for r in results),'blocked':sum(r.get('decision')=='BLOCKED' for r in results)}
if __name__=='__main__':print(json.dumps(run(),indent=2))
