#!/usr/bin/env python3
"""Apply unchanged parent research rules to the separately frozen 2016 window."""
import csv,hashlib,json,random
from decimal import Decimal
from datetime import timedelta
from pathlib import Path
import jpy_inside_dev as parent
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def validate(s):
 fixed={'candidate_id':'TRZ-JPY-INSIDE-FADE-2016-DEV-001','parent_candidate':'TRZ-JPY-INSIDE-FADE-DEV-001','parent_spec_sha256':'1e8b4082e7782d787d2d388a5bf7ac4ab41f8f282746b575facaec48f35fde87','symbol':'USDJPY','development_year':2016,'random_seed':42914,'random_controls':100};notes={'evaluation_label','rules'}
 if set(s)!=set(fixed)|notes or any(type(s[k])!=type(v) or s[k]!=v for k,v in fixed.items()) or any(not isinstance(s[k],str) or not s[k].strip() for k in notes):raise ValueError('unsupported frozen transfer specification')
def eligible(rows):
 out=[];examined=0
 for i in range(3,len(rows)-4):
  t=parent.time(rows[i])
  if t.year!=2016 or t.weekday()>=5 or t.hour!=8 or t.minute!=0:continue
  examined+=1;times=[parent.time(x) for x in rows[i-3:i+5]]
  if any(b-a!=timedelta(minutes=15) for a,b in zip(times,times[1:])):continue
  mother,inside,trigger=rows[i-3:i];ih=Decimal(inside['bid_high']);il=Decimal(inside['bid_low']);close=Decimal(trigger['bid_close']);contained=ih<Decimal(mother['bid_high']) and il>Decimal(mother['bid_low']);up=contained and Decimal(trigger['bid_high'])>ih and close<ih;down=contained and Decimal(trigger['bid_low'])<il and close>il;out.append((i,'short' if up and not down else 'long' if down and not up else None))
 return out,examined
def run():
 spec=ROOT/'config/usdjpy_inside_fade_2016_transfer_v1.json';s=json.loads(spec.read_text());validate(s);parentspec=ROOT/'config/usdjpy_inside_fade_dev_v1.json';parent.validate(json.loads(parentspec.read_text()));data=ROOT/'data/evtradelabs/canonical/USDJPY_2016_M15.csv';proof=json.loads((ROOT/'evidence/ev-canonical/USDJPY_2016.json').read_text())
 if sha(parentspec)!=s['parent_spec_sha256'] or sha(data)!=proof['canonical_sha256']:raise ValueError('parent spec or data provenance mismatch')
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 pool,examined=eligible(rows);signals=[(i,side) for i,side in pool if side];ledger=[parent.fill(rows,i,side) for i,side in signals];indices=[i for i,_ in pool];sides=[side for _,side in signals];rng=random.Random(42914);controls=[]
 for _ in range(100):
  chosen=sorted(rng.sample(indices,len(sides)));shuffled=sides[:];rng.shuffle(shuffled);controls.append(str(sum((Decimal(parent.fill(rows,i,side)['net_pips']) for i,side in zip(chosen,shuffled)),Decimal(0))))
 base=ROOT/'evidence/research-candidates/TRZ-JPY-INSIDE-FADE-2016-DEV-001';base.mkdir(parents=True,exist_ok=True);ledgerfile=base/'development-ledger.json';ledgerfile.write_text(json.dumps(ledger,indent=2)+'\n');net=sum((Decimal(x['net_pips']) for x in ledger),Decimal(0));n=len(ledger)
 report={'candidate_id':s['candidate_id'],'parent_candidate':s['parent_candidate'],'decision':'NO_GO','state':'EXPLORATORY_TRANSFER_ONLY','period':'2016 only','spec_sha256':sha(spec),'parent_spec_sha256':sha(parentspec),'data_sha256':sha(data),'engine_sha256':sha(Path(__file__)),'parent_engine_sha256':sha(ROOT/'workers/jpy_inside_dev.py'),'ledger_sha256':sha(ledgerfile),'session_opens_examined':examined,'eligible_sessions':len(pool),'sessions_excluded_for_gaps':examined-len(pool),'trades':n,'net_pips':str(net),'expectancy_pips':str(net/n) if n else None,'control_totals_pips':controls,'controls_at_least_as_good':sum(Decimal(x)>=net for x in controls),'limitations':['Year selected after observing 2017; not an untouched holdout or preregistration.','Same EVTradeLabs source family; does not establish independent market data.','Assumed costs and fixed time exit; no protective stop or funded account rules.','No 2021 data used; broader multiple testing and news completeness unresolved.']}
 (base/'report.json').write_text(json.dumps(report,indent=2)+'\n');return report
if __name__=='__main__':print(json.dumps(run(),indent=2))
