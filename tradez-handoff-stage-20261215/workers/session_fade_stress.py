#!/usr/bin/env python3
"""Hypothetical cost and isolated two-copy bar-open account stress."""
import csv,hashlib,json
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
from netting_portfolio_replay import replay
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def hashes():return {x:sha(ROOT/'workers'/x) for x in ('session_fade_stress.py','netting_portfolio_replay.py','netting_account.py','netting_book.py','financing_stress.py')}
def run():
 base=ROOT/'evidence/research-candidates/TRZ-JPY-SESSION-FADE-MULTI-DEV-001';report=json.loads((base/'report.json').read_text());proof=json.loads((base/'independent-replay.json').read_text());ledgerfile=base/'development-ledger.json'
 if proof.get('decision')!='REPLAY_MATCH' or proof.get('report_sha256')!=sha(base/'report.json') or proof.get('ledger_sha256')!=sha(ledgerfile) or report['ledger_sha256']!=sha(ledgerfile):raise ValueError('current independently replayed ledger required')
 data={}
 for year,digest in report['data_sha256'].items():
  path=ROOT/'data/evtradelabs/canonical'/f'USDJPY_{year}_M15.csv'
  if sha(path)!=digest:raise ValueError('stale price data')
  with path.open(newline='',encoding='utf-8') as f:
   for row in csv.DictReader(f):data[row['timestamp_utc']]=row
 ledger=json.loads(ledgerfile.read_text());n=len(ledger);net=sum((Decimal(x['net_pips']) for x in ledger),Decimal(0));cases=[('baseline',Decimal(0)),('extra_1_pip_spread',Decimal(1)),('double_slippage',Decimal('1.6')),('combined',Decimal('2.6'))];windows=[]
 for index,trade in enumerate(ledger):
  start=datetime.fromisoformat(trade['entry_utc'].replace('Z','+00:00'));ticks=[]
  for step in range(5):
   when=(start+timedelta(minutes=15*step)).strftime('%Y-%m-%dT%H:%M:%SZ');row=data.get(when)
   if row is None:raise ValueError('missing account mark')
   ticks.append({'timestamp_utc':when,'symbol':'USDJPY','bid':row['bid_open'],'ask':row['ask_open']})
  orders=[]
  for copy in range(2):
   orders.extend([{'id':f'{copy}-entry','timestamp_utc':trade['entry_utc'],'symbol':'USDJPY','side':'buy' if trade['side']=='long' else 'sell','units':'1000','fill':trade['entry'],'commission_usd':'0.12'},{'id':f'{copy}-exit','timestamp_utc':trade['exit_utc'],'symbol':'USDJPY','side':'sell' if trade['side']=='long' else 'buy','units':'1000','fill':trade['exit'],'commission_usd':'0'}])
  config={'starting_balance_usd':5000,'max_quote_age_seconds':901,'daily_loss_limit_usd':100,'total_loss_limit_usd':250,'leverage':30,'max_open_positions':2,'reset_baseline':'balance'};day=start.date().isoformat();schedule={day:{'timestamp_utc':day+'T22:00:00Z','status':'closed','source':'synthetic intraday-only research assumption'}}
  try:
   account=replay(ticks,orders,config,schedule,{});windows.append({'entry_utc':trade['entry_utc'],'decision':account['decision'],'breaches':account['breaches']})
  except ValueError as exc:windows.append({'entry_utc':trade['entry_utc'],'decision':'BLOCKED','reason':str(exc)})
 result={'decision':'NO_GO_RESEARCH_STRESS_ONLY','ledger_sha256':sha(ledgerfile),'engine_sha256':hashes(),'trades':n,'cost_scenarios':[{'name':name,'additional_pips_per_trade':str(extra),'net_pips':str(net-extra*n)} for name,extra in cases],'account_probe':{'windows':len(windows),'blocked':sum(x['decision']=='BLOCKED' for x in windows),'breaches':sum(x['decision']=='RISK_BREACH' for x in windows),'records':windows},'limitations':['Cost stress is additive on a fixed ledger and not broker-calibrated.','Account tests use M15 opens, two identical copies, isolated windows and synthetic limits; they do not test full portfolio drawdown, intrabar marks, financing or verified funded rules.','USDJPY pips are not USD P&L without conversion and sizing.']}
 (base/'stress.json').write_text(json.dumps(result,indent=2)+'\n');return {'decision':result['decision'],'trades':n,'cost_scenarios':result['cost_scenarios'],'account_blocked':result['account_probe']['blocked'],'account_breaches':result['account_probe']['breaches']}
if __name__=='__main__':print(json.dumps(run(),indent=2))
