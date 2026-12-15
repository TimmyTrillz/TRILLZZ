#!/usr/bin/env python3
"""Fixed 2018 GBPUSD trend-pullback experiment and matched controls."""
import csv,hashlib,json,random
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def time(row):
 t=datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00'))
 if t.utcoffset()!=timedelta(0):raise ValueError('UTC required')
 return t
def validate(s):
 fixed={'candidate_id':'TRZ-GBP-PULLBACK-DEV-001','family':'three_bar_trend_pullback_v1','symbol':'GBPUSD','development_year':2018,'entry_hour_utc':8,'trend_bars':3,'holding_bars':4,'pip_size':0.0001,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2,'random_seed':61739,'random_controls':100};notes={'rationale','rules','risk_rules','failure_conditions'}
 if set(s)!=set(fixed)|notes or any(type(s[k])!=type(v) or s[k]!=v for k,v in fixed.items()) or any(not isinstance(s[k],str) or not s[k].strip() for k in notes):raise ValueError('unsupported frozen spec')
def eligible(rows):
 out=[];examined=0
 for i in range(4,len(rows)-4):
  t=time(rows[i])
  if t.year!=2018 or t.weekday()>=5 or t.hour!=8 or t.minute!=0:continue
  examined+=1;times=[time(x) for x in rows[i-4:i+5]]
  if any(b-a!=timedelta(minutes=15) for a,b in zip(times,times[1:])):continue
  bars=rows[i-4:i];move=[Decimal(x['bid_close'])-Decimal(x['bid_open']) for x in bars];first=Decimal(bars[0]['bid_open']);close=Decimal(bars[-1]['bid_close']);side='long' if all(x>0 for x in move[:3]) and move[3]<0 and close>first else 'short' if all(x<0 for x in move[:3]) and move[3]>0 and close<first else None
  out.append((i,side))
 return out,examined
def fill(rows,i,side):
 sign=1 if side=='long' else -1;pip=Decimal('0.0001');slip=Decimal('0.8')*pip;entry=Decimal(rows[i]['ask_open' if sign==1 else 'bid_open'])+sign*slip;exit=Decimal(rows[i+4]['bid_open' if sign==1 else 'ask_open'])-sign*slip
 return {'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+4]['timestamp_utc'],'side':side,'entry':str(entry),'exit':str(exit),'net_pips':str((exit-entry)*sign/pip-Decimal('1.2'))}
def run():
 specfile=ROOT/'config/gbpusd_pullback_dev_v1.json';s=json.loads(specfile.read_text());validate(s);data=ROOT/'data/evtradelabs/canonical/GBPUSD_2018_M15.csv';proof=json.loads((ROOT/'evidence/ev-canonical/GBPUSD_2018.json').read_text())
 if sha(data)!=proof['canonical_sha256']:raise ValueError('data hash mismatch')
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 pool,examined=eligible(rows);signals=[(i,side) for i,side in pool if side];ledger=[fill(rows,i,side) for i,side in signals];rng=random.Random(61739);indices=[i for i,_ in pool];sides=[side for _,side in signals];controls=[]
 for _ in range(100):
  chosen=sorted(rng.sample(indices,len(sides)));shuffled=sides[:];rng.shuffle(shuffled);controls.append(str(sum((Decimal(fill(rows,i,side)['net_pips']) for i,side in zip(chosen,shuffled)),Decimal(0))))
 out=ROOT/'evidence/research-candidates/TRZ-GBP-PULLBACK-DEV-001';out.mkdir(parents=True,exist_ok=True);ledgerfile=out/'development-ledger.json';ledgerfile.write_text(json.dumps(ledger,indent=2)+'\n');n=len(ledger);net=sum((Decimal(x['net_pips']) for x in ledger),Decimal(0))
 result={'candidate_id':s['candidate_id'],'decision':'NO_GO','state':'DEVELOPMENT_RESEARCH_ONLY','period':'2018 only','spec_sha256':sha(specfile),'data_sha256':sha(data),'engine_sha256':sha(Path(__file__)),'ledger_sha256':sha(ledgerfile),'session_opens_examined':examined,'eligible_sessions':len(pool),'sessions_excluded_for_gaps':examined-len(pool),'trades':n,'net_pips':str(net),'expectancy_pips':str(net/n) if n else None,'control_totals_pips':controls,'controls_at_least_as_good':sum(Decimal(x)>=net for x in controls),'limitations':['2018 is development data, not independently untouched holdout.','Gaps, broker costs and intrabar risk remain unverified.','Controls match time, trade and direction counts and holding period, not regimes or multiple testing.','No protective stop, account validation, news filter or broker orders.']}
 (out/'report.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
