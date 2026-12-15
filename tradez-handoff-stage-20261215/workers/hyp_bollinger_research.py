#!/usr/bin/env python3
"""Frozen development-only bar-open Bollinger reversal, not broker execution."""
import csv,hashlib,json
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def time(row):
 t=datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00'))
 if t.utcoffset()!=timedelta(0):raise ValueError('UTC required')
 return t
def stats(window):
 prices=[Decimal(x['bid_close']) for x in window];mean=sum(prices,Decimal(0))/20;sd=(sum(((p-mean)**2 for p in prices),Decimal(0))/20).sqrt();return mean,sd
def validate(s):
 expected={'candidate_id':'HYP-FX-0001-FORMAL-V1','parent':'HYP-FX-0001','family':'asian_bollinger_compression_reversion_v1','symbol':'AUDUSD','development_year':2020,'timeframe_minutes':15,'entry_start_utc':3,'entry_end_exclusive_utc':6,'lookback_bars':20,'band_width_sigma':2.0,'entry_sigma':2.5,'max_band_width_pips':40,'maximum_hold_bars':6,'cooldown_bars':15,'stop_pips_at_bar_open':50,'target_pips_at_bar_open':35,'daily_realized_loss_limit_pips':150,'daily_reset_hour_utc':1,'position_units_research_only':1000,'pip_size':0.0001,'slippage_pips_each_fill':0.8,'commission_pips_round_trip':1.2}
 if set(s)!=set(expected)|{'rationale','rules','failure_conditions'} or any(type(s[k])!=type(v) or s[k]!=v for k,v in expected.items()):raise ValueError('unsupported frozen spec')
 if any(not isinstance(s[k],str) or not s[k].strip() for k in ('rationale','rules','failure_conditions')):raise ValueError('missing explanation')
def contiguous(rows):return all(time(b)-time(a)==timedelta(minutes=15) for a,b in zip(rows,rows[1:]))
def simulate(rows,s):
 pip=Decimal(str(s['pip_size']));slip=Decimal(str(s['slippage_pips_each_fill']))*pip;fee=Decimal(str(s['commission_pips_round_trip']));trades=[];last_exit=None;daily={}
 for i in range(20,len(rows)-7):
  t=time(rows[i]);day=(t-timedelta(hours=1)).date()
  if t.year!=2020 or t.weekday()>=5 or not 3<=t.hour<6 or daily.get(day,Decimal(0))<=-150:continue
  if last_exit and t<last_exit+timedelta(minutes=15*15):continue
  window=rows[i-20:i]
  if not contiguous(window+[rows[i]]):continue
  mean,sd=stats(window);last=Decimal(window[-1]['bid_close']);ranges=[Decimal(x['bid_high'])-Decimal(x['bid_low']) for x in window[-3:]]
  if sd==0 or 4*sd>=40*pip or not ranges[0]>ranges[1]>ranges[2]:continue
  side='short' if last>mean+Decimal('2.5')*sd else 'long' if last<mean-Decimal('2.5')*sd else None
  if not side:continue
  sign=Decimal(1) if side=='long' else Decimal(-1);entry=Decimal(rows[i]['ask_open' if side=='long' else 'bid_open'])+sign*slip;chosen=None;reason=None
  for step in range(1,7):
   j=i+step;obs=rows[j];when=time(obs)
   if when!=t+timedelta(minutes=15*step):raise ValueError('missing bar during open position')
   mark=Decimal(obs['bid_open' if side=='long' else 'ask_open']);move=(mark-entry)/pip*sign
   if move<=-50:reason='stop_at_open'
   elif move>=35:reason='target_at_open'
   else:
    preceding=rows[j-20:j];mu,_=stats(preceding);close=Decimal(preceding[-1]['bid_close'])
    if (side=='long' and close>=mu) or (side=='short' and close<=mu):reason='mean_cross_at_open'
    elif step==6:reason='time_exit'
   if reason:chosen=obs;break
  exit=Decimal(chosen['bid_open' if side=='long' else 'ask_open'])-sign*slip;net=(exit-entry)/pip*sign-fee;last_exit=time(chosen);daily[(last_exit-timedelta(hours=1)).date()]=daily.get((last_exit-timedelta(hours=1)).date(),Decimal(0))+net
  trades.append({'entry_utc':rows[i]['timestamp_utc'],'exit_utc':chosen['timestamp_utc'],'side':side,'entry':str(entry),'exit':str(exit),'net_pips':str(net),'exit_reason':reason})
 return trades
def run():
 specfile=ROOT/'config/hyp_fx_0001_formal_v1.json';s=json.loads(specfile.read_text());validate(s);data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';provenance=json.loads((ROOT/'evidence/ev-canonical/AUDUSD_2020.json').read_text())
 if sha(data)!=provenance['canonical_sha256']:raise ValueError('canonical source hash mismatch')
 with data.open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
 ledger=simulate(rows,s);out=ROOT/'evidence/research-candidates/HYP-FX-0001-FORMAL-V1';out.mkdir(parents=True,exist_ok=True);path=out/'development-ledger.json';path.write_text(json.dumps(ledger,indent=2)+'\n',encoding='utf-8');n=len(ledger);net=sum((Decimal(x['net_pips']) for x in ledger),Decimal(0))
 report={'candidate_id':s['candidate_id'],'parent':s['parent'],'decision':'NO_GO','state':'DEVELOPMENT_RESEARCH_ONLY','period':'2020 only','spec_sha256':sha(specfile),'data_sha256':sha(data),'engine_sha256':sha(Path(__file__)),'ledger_sha256':sha(path),'trades':n,'net_pips':str(net),'expectancy_pips':str(net/n) if n else None,'limitations':['This is a separately formalised research variant, not proof that the model approved the corrections.','2020 source completeness, broker costs, tick execution, news and funded rules remain unverified.','Stops are sampled at bar opens; losses can exceed 50 pips.','No untouched holdout or preregistration established.']}
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');return report
if __name__=='__main__':print(json.dumps(run(),indent=2))
