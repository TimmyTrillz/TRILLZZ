#!/usr/bin/env python3
"""Separate Decimal replay of frozen tick-probe orders; never imports tick engine."""
import csv,hashlib,io,json,zipfile
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1048576),b''):h.update(block)
 return h.hexdigest()
def parse(s):
 d=datetime.fromisoformat(s.replace('Z','+00:00'))
 if d.tzinfo is None:raise ValueError('missing timezone')
 return d.astimezone(timezone.utc)
def replay(ticks,order):
 start=parse(order['entry_utc']);end=parse(order['deadline_utc']);u=Decimal(str(order['pip_size']))
 slip=Decimal(str(order['slippage_pips_each_fill']))*u;fee=Decimal(str(order['commission_pips_round_trip']))
 stop=Decimal(str(order['stop_pips']));target=Decimal(str(order['target_pips']));side=order['side'];maxgap=order['max_gap_seconds']
 if start>=end or start.date()!=end.date() or side not in ('long','short') or any(not x.is_finite() for x in (u,slip,fee,stop,target)) or u<=0 or slip<0 or fee<0 or stop<=0 or target<=0 or not 0<maxgap<=3600:raise ValueError('invalid order')
 buy=None;last=None;last_all=None
 for quote in ticks:
  when=parse(quote['timestamp_utc']);bid=Decimal(str(quote['bid']));ask=Decimal(str(quote['ask']))
  if last_all is not None and when<last_all:raise ValueError('quote order')
  last_all=when
  if not bid.is_finite() or not ask.is_finite() or bid<=0 or ask<bid:raise ValueError('invalid quote')
  if when<start:continue
  if buy is None:
   if when>end or (when-start).total_seconds()>maxgap:raise ValueError('no timely entry')
   buy=(ask+slip) if side=='long' else (bid-slip);opened=when
  elif (when-last).total_seconds()>maxgap:raise ValueError('quote gap')
  last=when;mark=bid if side=='long' else ask;delta=(mark-buy)/u*(1 if side=='long' else -1)
  if delta<=-stop:reason='stop'
  elif delta>=target:reason='target'
  elif when>=end:reason='time'
  else:continue
  fill=mark-slip if side=='long' else mark+slip
  return {'entry_utc':opened.isoformat(),'exit_utc':when.isoformat(),'side':side,'entry':str(buy),'exit':str(fill),'exit_reason':reason,'net_pips':str((fill-buy)/u*(1 if side=='long' else -1)-fee)}
 raise ValueError('no timely exit')
def run():
 source=ROOT/'evidence/tick-replay/TRZ-HOLD4-001/histdata-dec2020-probe.json';record=json.loads(source.read_text())
 specpath=ROOT/'queue/research-specs/TRZ-HOLD4-001.json';spec=json.loads(specpath.read_text());spec_hash=sha(specpath)
 archive=ROOT/'data/histdata/inbox/HISTDATA_COM_ASCII_AUDUSD_T_202012.zip';ledger=ROOT/'evidence/research-candidates/TRZ-HOLD4-001'/spec_hash/'is-ledger.json'
 checks={'spec_sha256':sha(specpath),'tick_archive_sha256':sha(archive),'bar_ledger_sha256':sha(ledger),'tick_engine_sha256':sha(ROOT/'workers/tick_execution.py'),'probe_sha256':sha(ROOT/'workers/histdata_tick_probe.py')}
 if any(record.get(k)!=v for k,v in checks.items()):raise ValueError('input or engine hash mismatch')
 indexed={x['entry_utc']:x for x in json.loads(ledger.read_text())};windows=[]
 for outcome in record['results']:
  if 'result' not in outcome:raise ValueError('blocked primary tick window')
  signal=outcome['signal_entry_utc'];base=indexed[signal];start=parse(signal);end=start+timedelta(minutes=15*spec['max_hold_bars'])
  windows.append({'start':start,'end':end,'side':base['side'],'expected':outcome['result'],'ticks':[]})
 with zipfile.ZipFile(archive) as z:
  members=[n for n in z.namelist() if n.lower().endswith('.csv')]
  if len(members)!=1:raise ValueError('invalid archive')
  with io.TextIOWrapper(z.open(members[0]),encoding='utf-8',newline='') as h:
   for row in csv.reader(h):
    if len(row)!=4:raise ValueError('invalid tick row')
    local=datetime.strptime(row[0].strip(),'%Y%m%d %H%M%S%f');when=local.replace(tzinfo=timezone(timedelta(hours=-5))).astimezone(timezone.utc)
    for w in windows:
     if w['start']<=when<=w['end']+timedelta(seconds=60):w['ticks'].append({'timestamp_utc':when.isoformat(),'bid':row[1],'ask':row[2]})
 outcomes=[]
 for w in windows:
  order={'entry_utc':w['start'].isoformat(),'deadline_utc':w['end'].isoformat(),'side':w['side'],'pip_size':spec['pip_size'],'slippage_pips_each_fill':spec['slippage_pips_each_fill'],'commission_pips_round_trip':spec['commission_pips_round_trip'],'stop_pips':spec['stop_pips'],'target_pips':spec['target_pips'],'max_gap_seconds':60}
  actual=replay(w['ticks'],order);expected=w['expected']
  fields=('entry_utc','exit_utc','side','exit_reason');numeric=('entry','exit','net_pips')
  match=all(actual[k]==expected[k] for k in fields) and all(Decimal(actual[k])==Decimal(expected[k]) for k in numeric)
  outcomes.append({'signal_entry_utc':w['start'].isoformat(),'decision':'MATCH' if match else 'MISMATCH','actual':actual})
 result={'decision':'REPLAY_MATCH' if outcomes and all(x['decision']=='MATCH' for x in outcomes) else 'REPLAY_MISMATCH','source_probe_sha256':sha(source),'independent_engine_sha256':sha(Path(__file__)),'windows':outcomes,'limitations':['Separate code but same machine, strategy signals and tick archive; not a third-party audit.','Five windows and hypothetical fills cannot validate profitability, news, account rules or multi-year data.']}
 out=source.parent/'independent-tick-replay.json';out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return {'decision':result['decision'],'windows':len(outcomes)}
if __name__=='__main__':print(json.dumps(run(),indent=2))
