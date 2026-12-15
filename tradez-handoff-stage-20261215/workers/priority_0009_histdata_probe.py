#!/usr/bin/env python3
"""Check a single stale-priority candidate's December signal and timed tick fills."""
import csv,hashlib,io,json,zipfile
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path
import tick_execution
from failed_break_histdata_replay import independent
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def dependencies():return {name:sha(ROOT/'workers'/name) for name in ('priority_0009_histdata_probe.py','tick_execution.py','failed_break_histdata_replay.py')}
def run():
 cid='STRUCT-FX-0009';review=ROOT/'evidence/research-feedback/priority-reviews'/f'{cid}.json';r=json.loads(review.read_text());spec=ROOT/'queue/research-specs'/f'{cid}.json';s=json.loads(spec.read_text());archive=ROOT/'data/histdata/inbox/HISTDATA_COM_ASCII_AUDUSD_T_202012.zip';meta=json.loads((ROOT/'evidence/histdata-data-ingest/AUDUSD_HISTDATA_COM_ASCII_AUDUSD_T_202012.json').read_text());ledger=ROOT/'evidence/research-candidates'/cid/r['spec_sha256']/'is-ledger.json'
 if r.get('state')!='DEVELOPMENT_LEDGER_REPRODUCED' or sha(spec)!=r['spec_sha256'] or sha(ledger)!=r['old_ledger_sha256'] or sha(archive)!=meta['source_sha256'] or s.get('adapter')!='four_bar_trend_v1' or s.get('direction')!='reversal' or s.get('entry_hour_utc')!=7:raise ValueError('stale or unsupported candidate evidence')
 trades=[x for x in json.loads(ledger.read_text()) if x['entry_utc'].startswith('2020-12-')]
 if len(trades)!=1:raise ValueError('expected one December development trade')
 trade=trades[0];start=tick_execution.instant(trade['entry_utc']);end=tick_execution.instant(trade['exit_utc']);bars={};ticks=[]
 with zipfile.ZipFile(archive) as z:
  names=[n for n in z.namelist() if n.lower().endswith('.csv')]
  if len(names)!=1:raise ValueError('invalid archive')
  with io.TextIOWrapper(z.open(names[0]),encoding='utf-8',newline='') as f:
   for row in csv.reader(f):
    if len(row)!=4:raise ValueError('invalid quote row')
    t=(datetime.strptime(row[0].strip(),'%Y%m%d %H%M%S%f')+timedelta(hours=5)).replace(tzinfo=timezone.utc)
    if start-timedelta(hours=1)<=t<start:
     bid=Decimal(row[1]);ask=Decimal(row[2])
     if not bid.is_finite() or not ask.is_finite() or bid<=0 or ask<bid:raise ValueError('invalid quote')
     key=t.replace(minute=t.minute//15*15,second=0,microsecond=0);b=bars.setdefault(key,{'open':bid,'close':bid});b['close']=bid
    if start<=t<=end+timedelta(seconds=60):ticks.append({'timestamp_utc':t.isoformat(),'bid':row[1],'ask':row[2]})
 required=[start-timedelta(minutes=15*j) for j in (4,3,2,1)]
 if any(x not in bars for x in required):raise ValueError('missing source signal bars')
 moves=[bars[x]['close']-bars[x]['open'] for x in required];hist_side='short' if all(x>0 for x in moves) else 'long' if all(x<0 for x in moves) else 'none';matched=hist_side==trade['side'];result={'candidate_id':cid,'decision':'NO_GO','state':'SOURCE_SIGNAL_MATCH' if matched else 'SOURCE_SIGNAL_MISMATCH','entry_utc':start.isoformat(),'ev_side':trade['side'],'histdata_side':hist_side,'bar_moves':[str(x) for x in moves],'spec_sha256':sha(spec),'review_sha256':sha(review),'ledger_sha256':sha(ledger),'archive_sha256':sha(archive),'dependency_sha256':dependencies(),'limitations':['A single source-separated December window, not full 2020 or an untouched holdout.','HistData liquidity provenance and complete tick coverage remain unverified.','Costs are hypothetical and the previous report lacks its original engine hash.']}
 if matched:
  order={'entry_utc':start.isoformat(),'deadline_utc':end.isoformat(),'side':hist_side,'pip_size':0.0001,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2,'stop_pips':None,'target_pips':None,'max_gap_seconds':60}
  try:
   primary=tick_execution.simulate(ticks,order);other=independent(ticks,start,end,hist_side);result.update({'tick_replay':'MATCH' if all(primary[k]==v for k,v in other.items()) else 'MISMATCH','ev_bar_net_pips':trade['net_pips'],'tick_net_pips':primary['net_pips']})
  except ValueError as exc:result.update({'tick_replay':'BLOCKED','reason':str(exc)})
 out=ROOT/'evidence/research-feedback/priority-reviews'/f'{cid}-histdata.json';out.write_text(json.dumps(result,indent=2)+'\n');return result
def maybe_run():
 cid='STRUCT-FX-0009';review=ROOT/'evidence/research-feedback/priority-reviews'/f'{cid}.json';out=review.parent/(cid+'-histdata.json')
 if out.exists() and review.exists():
  r=json.loads(review.read_text());ledger=ROOT/'evidence/research-candidates'/cid/r['spec_sha256']/'is-ledger.json';expected={'spec_sha256':sha(ROOT/'queue/research-specs'/f'{cid}.json'),'review_sha256':sha(review),'ledger_sha256':sha(ledger),'archive_sha256':sha(ROOT/'data/histdata/inbox/HISTDATA_COM_ASCII_AUDUSD_T_202012.zip'),'dependency_sha256':dependencies()};previous=json.loads(out.read_text())
  if all(previous.get(k)==v for k,v in expected.items()):return previous
 return run()
if __name__=='__main__':print(json.dumps(maybe_run(),indent=2))
