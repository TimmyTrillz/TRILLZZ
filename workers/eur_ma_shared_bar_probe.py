#!/usr/bin/env python3
"""Research-only two-copy netting stress from EURUSD 2019 M15 opens."""
import csv,hashlib,json
from datetime import datetime,timedelta,timezone
from pathlib import Path
from netting_portfolio_replay import replay
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def instant(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def run():
 base=ROOT/'evidence/research-candidates/TRZ-EUR-MA-CROSS-DEV-001';report=json.loads((base/'report.json').read_text());proof=json.loads((base/'independent-replay.json').read_text());ledgerfile=base/'development-ledger.json';source=ROOT/'data/evtradelabs/canonical/EURUSD_2019_M15.csv'
 if proof.get('decision')!='REPLAY_MATCH' or proof.get('report_sha256')!=sha(base/'report.json') or report['data_sha256']!=sha(source) or report['ledger_sha256']!=sha(ledgerfile):raise ValueError('current independently replayed ledger required')
 ledger=json.loads(ledgerfile.read_text());
 if not ledger:raise ValueError('no trades available')
 start=instant(ledger[0]['entry_utc']);end=instant(ledger[-1]['exit_utc']);ticks=[]
 with source.open(newline='',encoding='utf-8') as f:
  for x in csv.DictReader(f):
   t=instant(x['timestamp_utc'])
   if start<=t<=end:ticks.append({'timestamp_utc':x['timestamp_utc'],'symbol':'EURUSD','bid':x['bid_open'],'ask':x['ask_open']})
 orders=[]
 for idx,x in enumerate(ledger):
  for copy in range(2):
   orders.append({'id':f'{idx:04d}-{copy}-entry','timestamp_utc':x['entry_utc'],'symbol':'EURUSD','side':'buy' if x['side']=='long' else 'sell','units':'1000','fill':x['entry'],'commission_usd':'0.12'})
   orders.append({'id':f'{idx:04d}-{copy}-exit','timestamp_utc':x['exit_utc'],'symbol':'EURUSD','side':'sell' if x['side']=='long' else 'buy','units':'1000','fill':x['exit'],'commission_usd':'0'})
 config={'starting_balance_usd':5000,'max_quote_age_seconds':901,'daily_loss_limit_usd':100,'total_loss_limit_usd':250,'leverage':30,'max_open_positions':2,'reset_baseline':'balance'}
 schedule={};day=start.date()
 while day<=end.date():
  key=day.isoformat();schedule[key]={'timestamp_utc':key+'T22:00:00Z','status':'closed','source':'synthetic research assumption; strategy exits intraday'};day+=timedelta(days=1)
 result=replay(ticks,orders,config,schedule,{})
 evidence={'decision':'BAR_OPEN_TWO_COPY_STRESS_RESEARCH_ONLY','source_sha256':sha(source),'ledger_sha256':sha(ledgerfile),'engine_sha256':engine_hashes(),'candidate_id':report['candidate_id'],'account_assumptions':config,'copies':2,'units_per_copy':1000,'account_replay':result,'limitations':['M15 bar opens, not ticks; intrabar breaches cannot be detected.','Two identical copies of one candidate, not two independent strategies or a complete shared-account test.','Account limits, reset, leverage, financing and sizing are synthetic and not verified FundedNext terms.','No positions held across assumed rollover; no financing calibration or broker execution parity.']}
 (base/'shared-bar-stress.json').write_text(json.dumps(evidence,indent=2)+'\n');return {'decision':evidence['decision'],'risk_decision':result['decision'],'risk_checks':result['risk_checks'],'breaches':len(result['breaches']),'final_cash_usd':result['final_cash_usd']}
def engine_hashes():return {name:sha(ROOT/'workers'/name) for name in ('eur_ma_shared_bar_probe.py','netting_portfolio_replay.py','netting_account.py','netting_book.py','financing_stress.py')}
if __name__=='__main__':print(json.dumps(run(),indent=2))
