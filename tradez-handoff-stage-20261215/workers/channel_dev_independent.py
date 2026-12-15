#!/usr/bin/env python3
"""Separate implementation of the channel signal, fills and seeded controls."""
import csv,hashlib,json,random
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def simulate(rows):
 possibilities=[];actual=[];unit=Decimal('0.0001');slip=Decimal('0.8')*unit
 def value(i,side):
  sign=1 if side=='long' else -1;entry=Decimal(rows[i]['ask_open' if sign==1 else 'bid_open'])+sign*slip;exit=Decimal(rows[i+4]['bid_open' if sign==1 else 'ask_open'])-sign*slip
  return {'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+4]['timestamp_utc'],'side':side,'entry':str(entry),'exit':str(exit),'net_pips':str((exit-entry)*sign/unit-Decimal('1.2'))}
 for i in range(20,len(rows)-4):
  time=[datetime.fromisoformat(r['timestamp_utc'].replace('Z','+00:00')) for r in rows[i-20:i+5]];now=time[20]
  if any(x.utcoffset()!=timedelta(0) for x in time) or now.year!=2020 or now.weekday()>=5 or now.hour!=8 or now.minute!=0:continue
  if any((time[k+1]-time[k]).total_seconds()!=900 for k in range(24)):continue
  closing=Decimal(rows[i-1]['bid_close']);previous=[Decimal(rows[k]['bid_close']) for k in range(i-20,i-1)];side='long' if all(closing>x for x in previous) else 'short' if all(closing<x for x in previous) else None
  possibilities.append(i)
  if side:actual.append((i,side))
 ledger=[value(i,side) for i,side in actual];rng=random.Random(70123);totals=[];directions=[side for _,side in actual]
 for _ in range(100):
  shuffled=directions[:];indices=sorted(rng.sample(possibilities,len(directions)));rng.shuffle(shuffled)
  totals.append(str(sum((Decimal(value(i,side)['net_pips']) for i,side in zip(indices,shuffled)),Decimal(0))))
 return ledger,totals
def run():
 base=ROOT/'evidence/research-candidates/TRZ-CLOSE-CHANNEL-DEV-001';report=json.loads((base/'report.json').read_text());spec=ROOT/'config/close_channel_break_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';ledger=base/'development-ledger.json'
 for key,path in [('spec_sha256',spec),('data_sha256',data),('ledger_sha256',ledger)]:
  if report[key]!=sha(path):raise ValueError('stale '+key)
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 reproduced,controls=simulate(rows);expected=json.loads(ledger.read_text());trade_match=expected==reproduced;control_match=len(controls)==len(report['control_totals_pips']) and all(Decimal(x)==Decimal(y) for x,y in zip(controls,report['control_totals_pips']))
 result={'decision':'REPLAY_MATCH' if trade_match and control_match else 'REPLAY_MISMATCH','trade_match':trade_match,'controls_match':control_match,'trades':len(reproduced),'controls':len(controls),'spec_sha256':sha(spec),'data_sha256':sha(data),'ledger_sha256':sha(ledger),'report_sha256':sha(base/'report.json'),'replay_engine_sha256':sha(Path(__file__)),'limitations':['Separate implementation on the same machine and source; controls use the same pseudorandom generator.','The source has unresolved coverage gaps and broker costs are hypothetical.']}
 (base/'independent-replay.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
