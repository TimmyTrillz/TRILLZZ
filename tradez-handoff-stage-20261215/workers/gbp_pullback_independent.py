#!/usr/bin/env python3
"""Separate pullback signals, fills and random-control reconstruction."""
import csv,hashlib,json,random
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def simulate(rows):
 opportunities=[];signals=[]
 def trade(i,side):
  sign=1 if side=='long' else -1;unit=Decimal('0.0001');adj=Decimal('0.8')*unit;entry=Decimal(rows[i]['ask_open' if sign==1 else 'bid_open'])+sign*adj;exit=Decimal(rows[i+4]['bid_open' if sign==1 else 'ask_open'])-sign*adj
  return {'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+4]['timestamp_utc'],'side':side,'entry':str(entry),'exit':str(exit),'net_pips':str((exit-entry)*sign/unit-Decimal('1.2'))}
 for i in range(4,len(rows)-4):
  times=[datetime.fromisoformat(x['timestamp_utc'].replace('Z','+00:00')) for x in rows[i-4:i+5]];now=times[4]
  if any(t.utcoffset()!=timedelta(0) for t in times) or now.year!=2018 or now.weekday()>=5 or now.hour!=8 or now.minute!=0:continue
  if any((b-a).total_seconds()!=900 for a,b in zip(times,times[1:])):continue
  bars=rows[i-4:i];opens=[Decimal(x['bid_open']) for x in bars];closes=[Decimal(x['bid_close']) for x in bars]
  long=all(closes[j]>opens[j] for j in range(3)) and closes[3]<opens[3] and closes[3]>opens[0]
  short=all(closes[j]<opens[j] for j in range(3)) and closes[3]>opens[3] and closes[3]<opens[0]
  opportunities.append(i)
  if long or short:signals.append((i,'long' if long else 'short'))
 ledger=[trade(i,s) for i,s in signals];rng=random.Random(61739);sides=[s for _,s in signals];controls=[]
 for _ in range(100):
  indices=sorted(rng.sample(opportunities,len(sides)));directions=sides[:];rng.shuffle(directions);controls.append(str(sum((Decimal(trade(i,s)['net_pips']) for i,s in zip(indices,directions)),Decimal(0))))
 return ledger,controls
def run():
 base=ROOT/'evidence/research-candidates/TRZ-GBP-PULLBACK-DEV-001';report=json.loads((base/'report.json').read_text());spec=ROOT/'config/gbpusd_pullback_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/GBPUSD_2018_M15.csv';ledger=base/'development-ledger.json'
 for key,path in [('spec_sha256',spec),('data_sha256',data),('ledger_sha256',ledger)]:
  if report[key]!=sha(path):raise ValueError('stale '+key)
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 trades,controls=simulate(rows);tradematch=trades==json.loads(ledger.read_text());controlmatch=len(controls)==len(report['control_totals_pips']) and all(Decimal(a)==Decimal(b) for a,b in zip(controls,report['control_totals_pips']))
 result={'decision':'REPLAY_MATCH' if tradematch and controlmatch else 'REPLAY_MISMATCH','trade_match':tradematch,'controls_match':controlmatch,'trades':len(trades),'controls':len(controls),'spec_sha256':sha(spec),'data_sha256':sha(data),'ledger_sha256':sha(ledger),'report_sha256':sha(base/'report.json'),'replay_engine_sha256':sha(Path(__file__)),'limitations':['Separate code, same source, machine and pseudorandom generator.','Does not establish profitability or broker parity.']}
 (base/'independent-replay.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
