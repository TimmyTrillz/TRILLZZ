#!/usr/bin/env python3
"""Fixed development-only close-channel breakout with seeded matched controls."""
import csv,hashlib,json,random
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def timestamp(row):
 value=datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00'))
 if value.utcoffset()!=timedelta(0):raise ValueError('timezone must be UTC')
 return value
def validate(s):
 fixed={'candidate_id':'TRZ-CLOSE-CHANNEL-DEV-001','family':'close_channel_breakout_v1','symbol':'AUDUSD','development_year':2020,'timeframe_minutes':15,'entry_hour_utc':8,'prior_closes':19,'holding_bars':4,'pip_size':0.0001,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2,'random_controls':100,'random_seed':70123}
 notes={'rationale','rules','risk_rules','failure_conditions'}
 if set(s)!=set(fixed)|notes or any(type(s[k])!=type(v) or s[k]!=v for k,v in fixed.items()) or any(not isinstance(s[k],str) or not s[k].strip() for k in notes):raise ValueError('unsupported frozen specification')
def eligible(rows):
 output=[]
 for i in range(20,len(rows)-4):
  t=timestamp(rows[i])
  if t.year!=2020 or t.weekday()>=5 or t.hour!=8 or t.minute!=0:continue
  span=rows[i-20:i+5];times=[timestamp(x) for x in span]
  if any(b-a!=timedelta(minutes=15) for a,b in zip(times,times[1:])):continue
  closes=[Decimal(x['bid_close']) for x in rows[i-20:i]];signal=closes[-1];direction='long' if signal>max(closes[:-1]) else 'short' if signal<min(closes[:-1]) else None
  output.append((i,direction))
 return output
def fill(rows,i,side):
 unit=Decimal('0.0001');slip=Decimal('0.8')*unit;sign=1 if side=='long' else -1
 entry=Decimal(rows[i]['ask_open' if side=='long' else 'bid_open'])+sign*slip;exit=Decimal(rows[i+4]['bid_open' if side=='long' else 'ask_open'])-sign*slip
 return {'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+4]['timestamp_utc'],'side':side,'entry':str(entry),'exit':str(exit),'net_pips':str((exit-entry)*sign/unit-Decimal('1.2'))}
def run():
 specfile=ROOT/'config/close_channel_break_dev_v1.json';s=json.loads(specfile.read_text());validate(s);data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';provenance=json.loads((ROOT/'evidence/ev-canonical/AUDUSD_2020.json').read_text())
 if sha(data)!=provenance['canonical_sha256']:raise ValueError('data provenance hash mismatch')
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 pool=eligible(rows);session_opens=sum(1 for i in range(20,len(rows)-4) if (t:=timestamp(rows[i])).year==2020 and t.weekday()<5 and t.hour==8 and t.minute==0);selected=[(i,x) for i,x in pool if x];ledger=[fill(rows,i,x) for i,x in selected];rng=random.Random(70123);controls=[];indices=[i for i,_ in pool];sides=[x for _,x in selected]
 for _ in range(100):
  chosen=sorted(rng.sample(indices,len(sides)));direction=sides[:];rng.shuffle(direction)
  controls.append(str(sum((Decimal(fill(rows,i,x)['net_pips']) for i,x in zip(chosen,direction)),Decimal(0))))
 total=sum((Decimal(x['net_pips']) for x in ledger),Decimal(0));out=ROOT/'evidence/research-candidates/TRZ-CLOSE-CHANNEL-DEV-001';out.mkdir(parents=True,exist_ok=True);ledgerfile=out/'development-ledger.json';ledgerfile.write_text(json.dumps(ledger,indent=2)+'\n',encoding='utf-8')
 report={'candidate_id':s['candidate_id'],'decision':'NO_GO','state':'DEVELOPMENT_RESEARCH_ONLY','period':'2020 only','spec_sha256':sha(specfile),'data_sha256':sha(data),'engine_sha256':sha(Path(__file__)),'ledger_sha256':sha(ledgerfile),'session_opens_examined':session_opens,'eligible_sessions':len(pool),'sessions_excluded_for_gaps':session_opens-len(pool),'trades':len(ledger),'net_pips':str(total),'expectancy_pips':str(total/len(ledger)) if ledger else None,'control_totals_pips':controls,'controls_at_least_as_good':sum(Decimal(x)>=total for x in controls),'limitations':['2020 development data and its gaps cannot establish an edge; sessions with incomplete lookback or holding bars are excluded and can bias results.','Costs are hypothetical; bar-open execution does not model intrabar risk.','Controls match entry time, direction counts, holding period and trade count; they are not adjusted for regimes or multiple testing.','No 2021 data used; no verified funded account, news gate or untouched holdout.']}
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');return report
if __name__=='__main__':print(json.dumps(run(),indent=2))
