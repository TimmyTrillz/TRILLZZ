#!/usr/bin/env python3
"""Separate failed-break signal, execution and random-control reconstruction."""
import csv,hashlib,json,random
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def simulate(rows):
 opportunities=[];signals=[]
 def execute(i,side):
  sign=1 if side=='long' else -1;pip=Decimal('0.0001');slip=Decimal('0.8')*pip
  opened=Decimal(rows[i]['ask_open' if sign==1 else 'bid_open'])+sign*slip;closed=Decimal(rows[i+4]['bid_open' if sign==1 else 'ask_open'])-sign*slip
  return {'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+4]['timestamp_utc'],'side':side,'entry':str(opened),'exit':str(closed),'net_pips':str((closed-opened)*sign/pip-Decimal('1.2'))}
 for i in range(5,len(rows)-4):
  dates=[datetime.fromisoformat(x['timestamp_utc'].replace('Z','+00:00')) for x in rows[i-5:i+5]];now=dates[5]
  if any(t.utcoffset()!=timedelta(0) for t in dates) or now.year!=2020 or now.weekday()>=5 or now.hour!=8 or now.minute!=0:continue
  if any((dates[j+1]-dates[j]).total_seconds()!=900 for j in range(9)):continue
  top=max(Decimal(rows[j]['bid_high']) for j in range(i-5,i-1));bottom=min(Decimal(rows[j]['bid_low']) for j in range(i-5,i-1));bar=rows[i-1];c=Decimal(bar['bid_close']);up=Decimal(bar['bid_high'])>top>c;down=Decimal(bar['bid_low'])<bottom<c
  opportunities.append(i)
  if up!=down:signals.append((i,'short' if up else 'long'))
 ledger=[execute(i,side) for i,side in signals];rng=random.Random(87051);directions=[s for _,s in signals];controls=[]
 for _ in range(100):
  chosen=sorted(rng.sample(opportunities,len(directions)));shuffled=directions[:];rng.shuffle(shuffled);controls.append(str(sum((Decimal(execute(i,side)['net_pips']) for i,side in zip(chosen,shuffled)),Decimal(0))))
 return ledger,controls
def run():
 base=ROOT/'evidence/research-candidates/TRZ-FAILED-BREAK-DEV-001';report=json.loads((base/'report.json').read_text());spec=ROOT/'config/failed_break_fade_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';ledger=base/'development-ledger.json'
 for key,path in [('spec_sha256',spec),('data_sha256',data),('ledger_sha256',ledger)]:
  if report[key]!=sha(path):raise ValueError('stale '+key)
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 trades,controls=simulate(rows);trade_match=trades==json.loads(ledger.read_text());control_match=len(controls)==len(report['control_totals_pips']) and all(Decimal(a)==Decimal(b) for a,b in zip(controls,report['control_totals_pips']))
 result={'decision':'REPLAY_MATCH' if trade_match and control_match else 'REPLAY_MISMATCH','trade_match':trade_match,'controls_match':control_match,'trades':len(trades),'controls':len(controls),'spec_sha256':sha(spec),'data_sha256':sha(data),'ledger_sha256':sha(ledger),'report_sha256':sha(base/'report.json'),'replay_engine_sha256':sha(Path(__file__)),'limitations':['Separate code, same source and random generator.','Match does not prove profitability, market completeness or broker parity.']}
 (base/'independent-replay.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
