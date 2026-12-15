#!/usr/bin/env python3
"""Apply netting/risk replay to actual recorded tick-probe fills, research only."""
import csv,hashlib,io,json,zipfile
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path
from netting_portfolio_replay import replay
from tick_execution import instant
ROOT=Path(__file__).resolve().parents[1]
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def run():
 folder=ROOT/'evidence/tick-replay/TRZ-HOLD4-001';source=folder/'histdata-dec2020-probe.json';proof=folder/'independent-tick-replay.json'
 primary=json.loads(source.read_text());independent=json.loads(proof.read_text())
 if independent.get('decision')!='REPLAY_MATCH' or independent.get('source_probe_sha256')!=sha(source) or independent.get('independent_engine_sha256')!=sha(ROOT/'workers/independent_tick_replay.py'):raise ValueError('tick replay proof missing or stale')
 archive=ROOT/'data/histdata/inbox/HISTDATA_COM_ASCII_AUDUSD_T_202012.zip'
 if sha(archive)!=primary['tick_archive_sha256']:raise ValueError('tick source hash mismatch')
 specfile=ROOT/'queue/research-specs/TRZ-HOLD4-001.json';spec=json.loads(specfile.read_text())
 if sha(specfile)!=primary['spec_sha256']:raise ValueError('candidate specification changed')
 windows=[]
 for item in primary['results']:
  if 'result' not in item:continue
  trade=item['result'];start=instant(trade['entry_utc']);end=instant(trade['exit_utc'])
  windows.append({'start':start,'end':end,'trade':trade,'ticks':[]})
 if not windows:raise ValueError('no complete tick-probe windows')
 with zipfile.ZipFile(archive) as z:
  names=[n for n in z.namelist() if n.lower().endswith('.csv')]
  if len(names)!=1:raise ValueError('unexpected archive format')
  with io.TextIOWrapper(z.open(names[0]),encoding='utf-8',newline='') as stream:
   for row in csv.reader(stream):
    if len(row)!=4:raise ValueError('invalid quote row')
    when=(datetime.strptime(row[0].strip(),'%Y%m%d %H%M%S%f')+timedelta(hours=5)).replace(tzinfo=timezone.utc)
    for w in windows:
     if w['start']<=when<=w['end']:w['ticks'].append({'timestamp_utc':when.isoformat(),'symbol':'AUDUSD','bid':row[1],'ask':row[2]})
 results=[];units=Decimal('10000');fee=Decimal(str(spec['commission_pips_round_trip']))*units*Decimal(str(spec['pip_size']))
 config={'starting_balance_usd':5000,'max_quote_age_seconds':60,'daily_loss_limit_usd':100,'total_loss_limit_usd':250,'leverage':30,'max_open_positions':2,'reset_baseline':'balance'}
 for w in windows:
  trade=w['trade'];side=trade['side'];day=w['start'].date().isoformat()
  orders=[{'id':'entry','timestamp_utc':trade['entry_utc'],'symbol':'AUDUSD','side':'buy' if side=='long' else 'sell','units':str(units),'fill':trade['entry'],'commission_usd':str(fee)},{'id':'exit','timestamp_utc':trade['exit_utc'],'symbol':'AUDUSD','side':'sell' if side=='long' else 'buy','units':str(units),'fill':trade['exit'],'commission_usd':'0'}]
  schedule={day:{'timestamp_utc':day+'T22:00:00Z','status':'charge','source':'synthetic assumption; no rollover during this window'}}
  try:
   result=replay(w['ticks'],orders,config,schedule,{})
   expected=Decimal('5000')+Decimal(trade['net_pips'])*Decimal(str(spec['pip_size']))*units
   if Decimal(result['final_cash_usd'])!=expected:raise ValueError('cash does not match tick execution ledger')
   results.append({'entry_utc':trade['entry_utc'],'decision':result['decision'],'final_cash_usd':result['final_cash_usd'],'risk_checks':result['risk_checks'],'breaches':result['breaches']})
  except ValueError as exc:results.append({'entry_utc':trade['entry_utc'],'decision':'BLOCKED','reason':str(exc)})
 evidence={'decision':'REAL_TICK_ACCOUNT_PROBE_RESEARCH_ONLY','source_tick_probe_sha256':sha(source),'independent_tick_replay_sha256':sha(proof),'tick_archive_sha256':sha(archive),'engines_sha256':engine_hashes(),'results':results,'limitations':['Single candidate and isolated intraday windows; not a concurrent portfolio or overnight test.','Account limits, size, leverage and rollover schedule are synthetic assumptions, not verified FundedNext rules.','Signals came from EV bars and fills use hypothetical execution costs.','No funded deployment is authorized.']}
 target=ROOT/'evidence/account-risk/histdata-dec2020-netting-probe.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
 return {'decision':evidence['decision'],'windows':len(results),'completed':sum(r['decision']!='BLOCKED' for r in results),'blocked':sum(r['decision']=='BLOCKED' for r in results)}
def engine_hashes():
 return {name:sha(ROOT/'workers'/name) for name in ('netting_histdata_probe.py','netting_portfolio_replay.py','netting_account.py','netting_book.py','financing_stress.py','tick_execution.py')}
if __name__=='__main__':print(json.dumps(run(),indent=2))
