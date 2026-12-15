#!/usr/bin/env python3
"""Frozen 2019 EURUSD MA crossover, research only with matched controls."""
import csv,hashlib,json,random
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def time(row):
 x=datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00'))
 if x.utcoffset()!=timedelta(0):raise ValueError('UTC required')
 return x
def validate(s):
 fixed={'candidate_id':'TRZ-EUR-MA-CROSS-DEV-001','family':'moving_average_cross_v1','symbol':'EURUSD','development_year':2019,'entry_hour_utc':8,'fast_period':8,'slow_period':32,'holding_bars':4,'pip_size':0.0001,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2,'random_seed':13729,'random_controls':100};notes={'rationale','rules','risk_rules','failure_conditions'}
 if set(s)!=set(fixed)|notes or any(type(s[k])!=type(v) or s[k]!=v for k,v in fixed.items()) or any(not isinstance(s[k],str) or not s[k].strip() for k in notes):raise ValueError('unsupported frozen spec')
def eligible(rows):
 out=[];examined=0
 for i in range(33,len(rows)-4):
  t=time(rows[i])
  if t.year!=2019 or t.weekday()>=5 or t.hour!=8 or t.minute!=0:continue
  examined+=1;times=[time(x) for x in rows[i-33:i+5]]
  if any(b-a!=timedelta(minutes=15) for a,b in zip(times,times[1:])):continue
  close=[Decimal(x['bid_close']) for x in rows[i-33:i]];before=sum(close[-9:-1])*4-sum(close[-33:-1]);after=sum(close[-8:])*4-sum(close[-32:]);side='long' if before<=0 and after>0 else 'short' if before>=0 and after<0 else None
  out.append((i,side))
 return out,examined
def fill(rows,i,side):
 sign=1 if side=='long' else -1;pip=Decimal('0.0001');slip=Decimal('0.8')*pip;entry=Decimal(rows[i]['ask_open' if sign==1 else 'bid_open'])+sign*slip;exit=Decimal(rows[i+4]['bid_open' if sign==1 else 'ask_open'])-sign*slip
 return {'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+4]['timestamp_utc'],'side':side,'entry':str(entry),'exit':str(exit),'net_pips':str((exit-entry)*sign/pip-Decimal('1.2'))}
def run():
 specfile=ROOT/'config/eurusd_ma_cross_dev_v1.json';s=json.loads(specfile.read_text());validate(s);data=ROOT/'data/evtradelabs/canonical/EURUSD_2019_M15.csv';proof=json.loads((ROOT/'evidence/ev-canonical/EURUSD_2019.json').read_text())
 if sha(data)!=proof['canonical_sha256']:raise ValueError('data hash mismatch')
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 pool,examined=eligible(rows);signals=[(i,side) for i,side in pool if side];ledger=[fill(rows,i,side) for i,side in signals];rng=random.Random(13729);indices=[i for i,_ in pool];sides=[s for _,s in signals];controls=[]
 for _ in range(100):
  chosen=sorted(rng.sample(indices,len(sides)));shuffled=sides[:];rng.shuffle(shuffled);controls.append(str(sum((Decimal(fill(rows,i,side)['net_pips']) for i,side in zip(chosen,shuffled)),Decimal(0))))
 out=ROOT/'evidence/research-candidates/TRZ-EUR-MA-CROSS-DEV-001';out.mkdir(parents=True,exist_ok=True);ledgerfile=out/'development-ledger.json';ledgerfile.write_text(json.dumps(ledger,indent=2)+'\n');n=len(ledger);net=sum((Decimal(x['net_pips']) for x in ledger),Decimal(0))
 result={'candidate_id':s['candidate_id'],'decision':'NO_GO','state':'DEVELOPMENT_RESEARCH_ONLY','period':'2019 only','spec_sha256':sha(specfile),'data_sha256':sha(data),'engine_sha256':sha(Path(__file__)),'ledger_sha256':sha(ledgerfile),'session_opens_examined':examined,'eligible_sessions':len(pool),'sessions_excluded_for_gaps':examined-len(pool),'trades':n,'net_pips':str(net),'expectancy_pips':str(net/n) if n else None,'control_totals_pips':controls,'controls_at_least_as_good':sum(Decimal(x)>=net for x in controls),'limitations':['2019 development window may have been examined previously and is not a fresh holdout.','Excluded gaps may bias results; bar-open fills, slippage and commission are assumed.','No protective stop, real broker, verified news or account rules.','Controls match time, holding, trade and direction counts; not regime or multiple testing.']}
 (out/'report.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
