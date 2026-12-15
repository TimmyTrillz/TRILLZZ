#!/usr/bin/env python3
"""Pre-specified failed-breakout fade on development bars with matched controls."""
import csv,hashlib,json,random
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp(row):
 t=datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00'))
 if t.utcoffset()!=timedelta(0):raise ValueError('UTC required')
 return t
def validate(s):
 fixed={'candidate_id':'TRZ-FAILED-BREAK-DEV-001','family':'four_bar_failed_break_fade_v1','symbol':'AUDUSD','development_year':2020,'entry_hour_utc':8,'prior_range_bars':4,'holding_bars':4,'pip_size':0.0001,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2,'random_controls':100,'random_seed':87051};notes={'rationale','rules','risk_rules','failure_conditions'}
 if set(s)!=set(fixed)|notes or any(type(s[k])!=type(v) or s[k]!=v for k,v in fixed.items()) or any(not isinstance(s[k],str) or not s[k].strip() for k in notes):raise ValueError('unsupported frozen spec')
def eligible(rows):
 result=[];examined=0
 for i in range(5,len(rows)-4):
  t=stamp(rows[i])
  if t.year!=2020 or t.weekday()>=5 or t.hour!=8 or t.minute!=0:continue
  examined+=1;dates=[stamp(x) for x in rows[i-5:i+5]]
  if any(b-a!=timedelta(minutes=15) for a,b in zip(dates,dates[1:])):continue
  prior=rows[i-5:i-1];signal=rows[i-1];high=max(Decimal(x['bid_high']) for x in prior);low=min(Decimal(x['bid_low']) for x in prior);close=Decimal(signal['bid_close'])
  up=Decimal(signal['bid_high'])>high and close<high;down=Decimal(signal['bid_low'])<low and close>low
  side='short' if up and not down else 'long' if down and not up else None;result.append((i,side))
 return result,examined
def fill(rows,i,side):
 sign=1 if side=='long' else -1;unit=Decimal('0.0001');slip=Decimal('0.8')*unit;entry=Decimal(rows[i]['ask_open' if sign==1 else 'bid_open'])+sign*slip;exit=Decimal(rows[i+4]['bid_open' if sign==1 else 'ask_open'])-sign*slip
 return {'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+4]['timestamp_utc'],'side':side,'entry':str(entry),'exit':str(exit),'net_pips':str((exit-entry)*sign/unit-Decimal('1.2'))}
def run():
 specfile=ROOT/'config/failed_break_fade_dev_v1.json';s=json.loads(specfile.read_text());validate(s);data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';proof=json.loads((ROOT/'evidence/ev-canonical/AUDUSD_2020.json').read_text())
 if sha(data)!=proof['canonical_sha256']:raise ValueError('data provenance mismatch')
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 pool,examined=eligible(rows);signals=[(i,side) for i,side in pool if side];ledger=[fill(rows,i,side) for i,side in signals];rng=random.Random(87051);indices=[i for i,_ in pool];sides=[side for _,side in signals];controls=[]
 for _ in range(100):
  chosen=sorted(rng.sample(indices,len(sides)));shuffled=sides[:];rng.shuffle(shuffled);controls.append(str(sum((Decimal(fill(rows,i,side)['net_pips']) for i,side in zip(chosen,shuffled)),Decimal(0))))
 out=ROOT/'evidence/research-candidates/TRZ-FAILED-BREAK-DEV-001';out.mkdir(parents=True,exist_ok=True);ledgerfile=out/'development-ledger.json';ledgerfile.write_text(json.dumps(ledger,indent=2)+'\n');net=sum((Decimal(x['net_pips']) for x in ledger),Decimal(0));n=len(ledger)
 report={'candidate_id':s['candidate_id'],'decision':'NO_GO','state':'DEVELOPMENT_RESEARCH_ONLY','period':'2020 only','spec_sha256':sha(specfile),'data_sha256':sha(data),'engine_sha256':sha(Path(__file__)),'ledger_sha256':sha(ledgerfile),'session_opens_examined':examined,'eligible_sessions':len(pool),'sessions_excluded_for_gaps':examined-len(pool),'trades':n,'net_pips':str(net),'expectancy_pips':str(net/n) if n else None,'control_totals_pips':controls,'controls_at_least_as_good':sum(Decimal(x)>=net for x in controls),'limitations':['Data from 2020 has been reused during development and contains unresolved gaps; excluded windows may bias results.','Broker costs are not verified; a four-bar time exit has no protective stop.','Controls match time, direction, count and hold, not market regime or multiple testing.','No 2021 inputs, broker rules, news validation, untouched holdout or live execution.']}
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':print(json.dumps(run(),indent=2))
