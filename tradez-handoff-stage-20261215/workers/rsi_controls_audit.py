#!/usr/bin/env python3
"""Independently reconstruct RSI random-control sample and mark-to-market totals."""
import csv,hashlib,json,random
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run():
 base=ROOT/'evidence/research-candidates/TRZ-RSI-REV-DEV-001';report=json.loads((base/'report.json').read_text());proof=json.loads((base/'independent-replay.json').read_text());specfile=ROOT/'config/rsi_reversal_dev_v1.json';spec=json.loads(specfile.read_text());source=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';ledgerfile=base/'development-ledger.json'
 for k,path in [('spec_sha256',specfile),('data_sha256',source),('ledger_sha256',ledgerfile)]:
  if report[k]!=sha(path) or proof[k]!=sha(path):raise ValueError('stale or mismatched '+k)
 if proof['decision']!='REPLAY_MATCH':raise ValueError('independent signal replay required')
 with source.open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
 pool=[];sides=[]
 for i in range(15,len(rows)-1):
  t=[datetime.fromisoformat(x['timestamp_utc'].replace('Z','+00:00')) for x in rows[i-15:i+2]];now=t[-2]
  if any(x.utcoffset()!=timedelta(0) for x in t) or now.year!=2020 or now.weekday()>=5 or now.hour!=8 or now.minute!=0:continue
  if any((b-a)!=timedelta(minutes=15) for a,b in zip(t,t[1:])):continue
  changes=[Decimal(rows[j+1]['bid_close'])-Decimal(rows[j]['bid_close']) for j in range(i-15,i-1)];u=sum((x for x in changes if x>0),Decimal(0));d=-sum((x for x in changes if x<0),Decimal(0));r=Decimal(50) if u+d==0 else 100*u/(u+d)
  pool.append(i)
  if r<30:sides.append('long')
  elif r>70:sides.append('short')
 rng=random.Random(spec['random_seed']);actual=[];unit=Decimal(str(spec['pip_size']));slip=Decimal(str(spec['slippage_pips_each_fill']));fee=Decimal(str(spec['commission_pips_round_trip']))
 for _ in range(spec['random_controls']):
  chosen=sorted(rng.sample(pool,len(sides)));directions=sides[:];rng.shuffle(directions);total=Decimal(0)
  for i,side in zip(chosen,directions):
   opening=Decimal(rows[i]['ask_open' if side=='long' else 'bid_open']);closing=Decimal(rows[i+1]['bid_open' if side=='long' else 'ask_open']);movement=(closing-opening)/unit*(1 if side=='long' else -1)
   total+=movement-2*slip-fee
  actual.append(str(total))
 matches=[Decimal(a)==Decimal(b) for a,b in zip(actual,report['control_totals_pips'])];ok=len(actual)==len(report['control_totals_pips']) and all(matches)
 record={'decision':'CONTROLS_MATCH' if ok else 'CONTROLS_MISMATCH','controls':len(actual),'mismatches':len(matches)-sum(matches),'report_sha256':sha(base/'report.json'),'source_sha256':sha(source),'audit_engine_sha256':sha(Path(__file__)),'limitations':['Reconstruction uses the same deterministic pseudorandom generator and original data.','Matched controls do not control for regime or multiple testing and are not proof of an edge.']}
 (base/'independent-controls-audit.json').write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8');return record
if __name__=='__main__':print(json.dumps(run(),indent=2))
