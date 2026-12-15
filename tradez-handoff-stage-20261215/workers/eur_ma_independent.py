#!/usr/bin/env python3
"""Separate MA crossover, execution and random-control implementation."""
import csv,hashlib,json,random
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def simulate(rows):
 opportunities=[];signals=[]
 def trade(i,side):
  sign=1 if side=='long' else -1;unit=Decimal('0.0001');adjust=Decimal('0.8')*unit;entry=Decimal(rows[i]['ask_open' if sign==1 else 'bid_open'])+sign*adjust;exit=Decimal(rows[i+4]['bid_open' if sign==1 else 'ask_open'])-sign*adjust
  return {'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+4]['timestamp_utc'],'side':side,'entry':str(entry),'exit':str(exit),'net_pips':str((exit-entry)*sign/unit-Decimal('1.2'))}
 for i in range(33,len(rows)-4):
  times=[datetime.fromisoformat(x['timestamp_utc'].replace('Z','+00:00')) for x in rows[i-33:i+5]];now=times[33]
  if any(t.utcoffset()!=timedelta(0) for t in times) or now.year!=2019 or now.weekday()>=5 or now.hour!=8 or now.minute!=0:continue
  if any((b-a).total_seconds()!=900 for a,b in zip(times,times[1:])):continue
  prior=[Decimal(rows[j]['bid_close']) for j in range(i-33,i-1)];current=[Decimal(rows[j]['bid_close']) for j in range(i-32,i)];old_fast=sum(prior[-8:])/8;old_slow=sum(prior)/32;new_fast=sum(current[-8:])/8;new_slow=sum(current)/32
  opportunities.append(i)
  if old_fast<=old_slow and new_fast>new_slow:signals.append((i,'long'))
  elif old_fast>=old_slow and new_fast<new_slow:signals.append((i,'short'))
 ledger=[trade(i,side) for i,side in signals];rng=random.Random(13729);sides=[side for _,side in signals];controls=[]
 for _ in range(100):
  indices=sorted(rng.sample(opportunities,len(sides)));shuffled=sides[:];rng.shuffle(shuffled);controls.append(str(sum((Decimal(trade(i,side)['net_pips']) for i,side in zip(indices,shuffled)),Decimal(0))))
 return ledger,controls
def run():
 base=ROOT/'evidence/research-candidates/TRZ-EUR-MA-CROSS-DEV-001';report=json.loads((base/'report.json').read_text());spec=ROOT/'config/eurusd_ma_cross_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/EURUSD_2019_M15.csv';ledger=base/'development-ledger.json'
 for key,path in [('spec_sha256',spec),('data_sha256',data),('ledger_sha256',ledger)]:
  if report[key]!=sha(path):raise ValueError('stale '+key)
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 trades,controls=simulate(rows);trade_match=trades==json.loads(ledger.read_text());control_match=len(controls)==len(report['control_totals_pips']) and all(Decimal(a)==Decimal(b) for a,b in zip(controls,report['control_totals_pips']))
 result={'decision':'REPLAY_MATCH' if trade_match and control_match else 'REPLAY_MISMATCH','trade_match':trade_match,'controls_match':control_match,'trades':len(trades),'controls':len(controls),'spec_sha256':sha(spec),'data_sha256':sha(data),'ledger_sha256':sha(ledger),'report_sha256':sha(base/'report.json'),'replay_engine_sha256':sha(Path(__file__)),'limitations':['Separate code uses the same machine, market source and pseudorandom generator.','Match does not establish profitability, independent market data, account compliance or broker parity.']}
 (base/'independent-replay.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
