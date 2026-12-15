#!/usr/bin/env python3
"""Frozen multi-year USDJPY UTC session-range fade; development only."""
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
 fixed={'candidate_id':'TRZ-JPY-SESSION-FADE-MULTI-DEV-001','family':'session_range_fade_v1','symbol':'USDJPY','development_years':[2017,2018,2019],'session_start_utc':0,'session_end_utc':6,'entry_hour_utc':8,'holding_bars':4,'pip_size':0.01,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2,'random_controls':100,'random_seed_base':31400};notes={'rationale','rules','risk_rules','failure_conditions'}
 if set(s)!=set(fixed)|notes or any(type(s[k])!=type(v) or s[k]!=v for k,v in fixed.items()) or any(not isinstance(s[k],str) or not s[k].strip() for k in notes):raise ValueError('unsupported frozen spec')
def opportunities(rows,year):
 result=[];examined=0
 for i in range(32,len(rows)-4):
  now=stamp(rows[i])
  if now.year!=year or now.weekday()>=5 or now.hour!=8 or now.minute!=0:continue
  examined+=1;times=[stamp(x) for x in rows[i-32:i+5]]
  if any(b-a!=timedelta(minutes=15) for a,b in zip(times,times[1:])):continue
  session=rows[i-32:i-8];high=max(Decimal(x['bid_high']) for x in session);low=min(Decimal(x['bid_low']) for x in session);close=Decimal(rows[i-1]['bid_close']);side='short' if close>high else 'long' if close<low else None;result.append((i,side))
 return result,examined
def fill(rows,i,side):
 unit=Decimal('0.01');slip=Decimal('0.8')*unit;sign=1 if side=='long' else -1;entry=Decimal(rows[i]['ask_open' if sign==1 else 'bid_open'])+sign*slip;exit=Decimal(rows[i+4]['bid_open' if sign==1 else 'ask_open'])-sign*slip
 return {'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+4]['timestamp_utc'],'side':side,'entry':str(entry),'exit':str(exit),'net_pips':str((exit-entry)*sign/unit-Decimal('1.2'))}
def run():
 specfile=ROOT/'config/usdjpy_session_range_fade_2017_2019_v1.json';s=json.loads(specfile.read_text());validate(s);alltrades=[];years={};hashes={}
 for year in s['development_years']:
  data=ROOT/'data/evtradelabs/canonical'/f'USDJPY_{year}_M15.csv';meta=json.loads((ROOT/'evidence/ev-canonical'/f'USDJPY_{year}.json').read_text());digest=sha(data)
  if digest!=meta['canonical_sha256']:raise ValueError('source hash mismatch '+str(year))
  with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
  pool,examined=opportunities(rows,year);signals=[(i,x) for i,x in pool if x];ledger=[fill(rows,i,x) for i,x in signals];indices=[i for i,_ in pool];sides=[x for _,x in signals];rng=random.Random(31400+year);controls=[]
  for _ in range(100):
   chosen=sorted(rng.sample(indices,len(sides)));shuffle=sides[:];rng.shuffle(shuffle);controls.append(str(sum((Decimal(fill(rows,i,x)['net_pips']) for i,x in zip(chosen,shuffle)),Decimal(0))))
  net=sum((Decimal(x['net_pips']) for x in ledger),Decimal(0));n=len(ledger);years[str(year)]={'session_opens_examined':examined,'eligible_sessions':len(pool),'sessions_excluded_for_gaps':examined-len(pool),'trades':n,'net_pips':str(net),'expectancy_pips':str(net/n) if n else None,'control_totals_pips':controls,'controls_at_least_as_good':sum(Decimal(x)>=net for x in controls)};alltrades.extend(ledger);hashes[str(year)]=digest
 out=ROOT/'evidence/research-candidates/TRZ-JPY-SESSION-FADE-MULTI-DEV-001';out.mkdir(parents=True,exist_ok=True);ledgerfile=out/'development-ledger.json';ledgerfile.write_text(json.dumps(alltrades,indent=2)+'\n');n=len(alltrades);net=sum((Decimal(x['net_pips']) for x in alltrades),Decimal(0));sessions=sum(x['eligible_sessions'] for x in years.values())
 report={'candidate_id':s['candidate_id'],'decision':'NO_GO','state':'MULTI_YEAR_DEVELOPMENT_ONLY','period':'2017-2019 only','spec_sha256':sha(specfile),'data_sha256':hashes,'engine_sha256':sha(Path(__file__)),'ledger_sha256':sha(ledgerfile),'years':years,'trades':n,'eligible_sessions':sessions,'net_pips':str(net),'expectancy_pips':str(net/n) if n else None,'trades_per_eligible_session':str(Decimal(n)/sessions) if sessions else None,'limitations':['All three years are exploratory development, not independent or untouched validation.','All price files belong to one source family; gaps, broker costs and news remain unverified.','Bar-open time exit does not model intrabar risk or protective stops.','Matched controls use the same data and are not multiple-testing corrected.','Pips do not imply USD account returns without sizing and currency conversion.']}
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':print(json.dumps(run(),indent=2))
