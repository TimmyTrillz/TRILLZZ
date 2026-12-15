#!/usr/bin/env python3
"""Predefined simple RSI reversal on 2020 bars, with matched random controls."""
import csv,hashlib,json,math,random
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FIELDS={'candidate_id','family','symbol','timeframe_minutes','development_year','rsi_period','oversold','overbought','entry_hour_utc','holding_bars','pip_size','slippage_pips_each_fill','commission_pips_round_trip','random_seed','random_controls','rationale','failure_conditions','risk_rules'}
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def dt(v):
 x=datetime.fromisoformat(v.replace('Z','+00:00'))
 if x.utcoffset()!=timedelta(0):raise ValueError('UTC required')
 return x
def validate(s):
 if set(s)!=FIELDS or s['candidate_id']!='TRZ-RSI-REV-DEV-001' or s['family']!='simple_rsi_extreme_reversal_v1' or s['symbol']!='AUDUSD' or s['development_year']!=2020 or s['timeframe_minutes']!=15 or s['holding_bars']!=1 or s['rsi_period']!=14 or s['oversold']!=30 or s['overbought']!=70 or s['entry_hour_utc']!=8 or s['random_seed']!=12641 or s['random_controls']!=100 or s['pip_size']!=0.0001 or s['slippage_pips_each_fill']!=0.8 or s['commission_pips_round_trip']!=1.2:raise ValueError('unsupported or changed frozen specification')
 if any(not isinstance(s[k],str) or not s[k].strip() for k in ('rationale','failure_conditions','risk_rules')):raise ValueError('missing rationale or risk rules')
def eligible(rows,s):
 p=s['rsi_period'];out=[]
 for i in range(p+1,len(rows)-1):
  ts=dt(rows[i]['timestamp_utc'])
  if ts.year!=2020 or ts.weekday()>=5 or ts.hour!=8 or ts.minute!=0:continue
  times=[dt(x['timestamp_utc']) for x in rows[i-p-1:i+2]]
  if any(b-a!=timedelta(minutes=15) for a,b in zip(times,times[1:])):continue
  close=[Decimal(x['bid_close']) for x in rows[i-p-1:i]]
  diffs=[b-a for a,b in zip(close,close[1:])];gain=sum((max(x,Decimal(0)) for x in diffs),Decimal(0));loss=sum((max(-x,Decimal(0)) for x in diffs),Decimal(0))
  strength=Decimal(50) if gain+loss==0 else Decimal(100)*gain/(gain+loss)
  side='long' if strength<30 else 'short' if strength>70 else None
  out.append((i,side))
 return out
def fill(rows,i,side,s):
 pip=Decimal(str(s['pip_size']));slip=Decimal(str(s['slippage_pips_each_fill']))*pip
 entry=Decimal(rows[i]['ask_open' if side=='long' else 'bid_open'])+(slip if side=='long' else -slip)
 exit=Decimal(rows[i+1]['bid_open' if side=='long' else 'ask_open'])+(-slip if side=='long' else slip)
 pnl=(exit-entry)/pip*(1 if side=='long' else -1)-Decimal(str(s['commission_pips_round_trip']))
 return {'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+1]['timestamp_utc'],'side':side,'entry':str(entry),'exit':str(exit),'net_pips':str(pnl)}
def run():
 specpath=ROOT/'config/rsi_reversal_dev_v1.json';s=json.loads(specpath.read_text(encoding='utf-8'));validate(s)
 source=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';proof=json.loads((ROOT/'evidence/ev-canonical/AUDUSD_2020.json').read_text(encoding='utf-8'))
 if sha(source)!=proof['canonical_sha256']:raise ValueError('source hash mismatch')
 with source.open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
 candidates=eligible(rows,s);signals=[(i,side) for i,side in candidates if side];ledger=[fill(rows,i,side,s) for i,side in signals]
 totals=[];rng=random.Random(s['random_seed']);pool=[i for i,_ in candidates];sides=[side for _,side in signals]
 for _ in range(s['random_controls']):
  sampled=sorted(rng.sample(pool,len(signals)));shuffled=sides[:];rng.shuffle(shuffled)
  totals.append(sum((Decimal(fill(rows,i,side,s)['net_pips']) for i,side in zip(sampled,shuffled)),Decimal(0)))
 net=sum((Decimal(x['net_pips']) for x in ledger),Decimal(0));n=len(ledger);control_better=sum(x>=net for x in totals)
 out=ROOT/'evidence/research-candidates/TRZ-RSI-REV-DEV-001';out.mkdir(parents=True,exist_ok=True)
 (out/'development-ledger.json').write_text(json.dumps(ledger,indent=2)+'\n',encoding='utf-8')
 report={'candidate_id':s['candidate_id'],'decision':'NO_GO','state':'DEVELOPMENT_RESEARCH_ONLY','spec_sha256':sha(specpath),'data_sha256':sha(source),'engine_sha256':sha(Path(__file__)),'ledger_sha256':sha(out/'development-ledger.json'),'period':'2020 only','eligible_sessions':len(pool),'trades':n,'net_pips':str(net),'expectancy_pips':str(net/n) if n else None,'control_seed':s['random_seed'],'control_totals_pips':[str(x) for x in totals],'controls_at_least_as_good':control_better,'limitations':['Exploratory 2020 data with gaps; no independent validation or untouched holdout.','Costs are assumptions, not verified broker terms.','Random controls match entry hour, trade count, direction counts and holding period, not market regime or statistical independence.','No position sizing, news filtering, or funded-account approval.']}
 (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');return report
if __name__=='__main__':print(json.dumps(run(),indent=2))
