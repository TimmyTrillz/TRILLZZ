#!/usr/bin/env python3
"""Independent inside-bar failed-break signals, fills and random controls."""
import csv,hashlib,json,random
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def simulate(rows,year=2017,seed=42913):
 opportunities=[];signals=[]
 def trade(i,side):
  sign=1 if side=='long' else -1;unit=Decimal('0.01');adjust=Decimal('0.8')*unit;opened=Decimal(rows[i]['ask_open' if sign==1 else 'bid_open'])+sign*adjust;closed=Decimal(rows[i+4]['bid_open' if sign==1 else 'ask_open'])-sign*adjust
  return {'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+4]['timestamp_utc'],'side':side,'entry':str(opened),'exit':str(closed),'net_pips':str((closed-opened)*sign/unit-Decimal('1.2'))}
 for i in range(3,len(rows)-4):
  dates=[datetime.fromisoformat(x['timestamp_utc'].replace('Z','+00:00')) for x in rows[i-3:i+5]];now=dates[3]
  if any(x.utcoffset()!=timedelta(0) for x in dates) or now.year!=year or now.weekday()>=5 or now.hour!=8 or now.minute!=0:continue
  if any((b-a).total_seconds()!=900 for a,b in zip(dates,dates[1:])):continue
  m,b,x=rows[i-3:i];high=Decimal(b['bid_high']);low=Decimal(b['bid_low']);contained=high<Decimal(m['bid_high']) and low>Decimal(m['bid_low']);upper=contained and Decimal(x['bid_high'])>high>Decimal(x['bid_close']);lower=contained and Decimal(x['bid_low'])<low<Decimal(x['bid_close']);opportunities.append(i)
  if upper!=lower:signals.append((i,'short' if upper else 'long'))
 ledger=[trade(i,side) for i,side in signals];rng=random.Random(seed);sides=[s for _,s in signals];controls=[]
 for _ in range(100):
  chosen=sorted(rng.sample(opportunities,len(sides)));directions=sides[:];rng.shuffle(directions);controls.append(str(sum((Decimal(trade(i,s)['net_pips']) for i,s in zip(chosen,directions)),Decimal(0))))
 return ledger,controls
def run():
 base=ROOT/'evidence/research-candidates/TRZ-JPY-INSIDE-FADE-DEV-001';report=json.loads((base/'report.json').read_text());spec=ROOT/'config/usdjpy_inside_fade_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/USDJPY_2017_M15.csv';ledger=base/'development-ledger.json'
 for key,path in [('spec_sha256',spec),('data_sha256',data),('ledger_sha256',ledger)]:
  if report[key]!=sha(path):raise ValueError('stale '+key)
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 trades,controls=simulate(rows);match=trades==json.loads(ledger.read_text());controls_match=len(controls)==len(report['control_totals_pips']) and all(Decimal(a)==Decimal(b) for a,b in zip(controls,report['control_totals_pips']))
 result={'decision':'REPLAY_MATCH' if match and controls_match else 'REPLAY_MISMATCH','trade_match':match,'controls_match':controls_match,'trades':len(trades),'controls':len(controls),'spec_sha256':sha(spec),'data_sha256':sha(data),'ledger_sha256':sha(ledger),'report_sha256':sha(base/'report.json'),'replay_engine_sha256':sha(Path(__file__)),'limitations':['Separate code, same source, machine and pseudorandom generator.','Not proof of edge, source independence or broker parity.']}
 (base/'independent-replay.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
