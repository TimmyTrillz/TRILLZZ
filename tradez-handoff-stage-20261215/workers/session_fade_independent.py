#!/usr/bin/env python3
"""Separate session range, execution and random controls for 2017-2019."""
import csv,hashlib,json,random
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def simulate(rows,year):
 options=[];signals=[]
 def trade(i,side):
  sign=1 if side=='long' else -1;unit=Decimal('0.01');slip=Decimal('0.008');entry=Decimal(rows[i]['ask_open' if sign==1 else 'bid_open'])+sign*slip;exit=Decimal(rows[i+4]['bid_open' if sign==1 else 'ask_open'])-sign*slip
  return {'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+4]['timestamp_utc'],'side':side,'entry':str(entry),'exit':str(exit),'net_pips':str((exit-entry)*sign/unit-Decimal('1.2'))}
 for i in range(32,len(rows)-4):
  times=[datetime.fromisoformat(x['timestamp_utc'].replace('Z','+00:00')) for x in rows[i-32:i+5]];now=times[32]
  if any(t.utcoffset()!=timedelta(0) for t in times) or now.year!=year or now.weekday()>=5 or now.hour!=8 or now.minute!=0:continue
  if any((b-a).total_seconds()!=900 for a,b in zip(times,times[1:])):continue
  earlier=[rows[j] for j in range(i-32,i-8)];price=Decimal(rows[i-1]['bid_close']);ceiling=max(Decimal(x['bid_high']) for x in earlier);floor=min(Decimal(x['bid_low']) for x in earlier);options.append(i)
  if price>ceiling:signals.append((i,'short'))
  elif price<floor:signals.append((i,'long'))
 ledger=[trade(i,side) for i,side in signals];rng=random.Random(31400+year);directions=[side for _,side in signals];controls=[]
 for _ in range(100):
  indices=sorted(rng.sample(options,len(directions)));shuffled=directions[:];rng.shuffle(shuffled);controls.append(str(sum((Decimal(trade(i,side)['net_pips']) for i,side in zip(indices,shuffled)),Decimal(0))))
 return ledger,controls
def run():
 base=ROOT/'evidence/research-candidates/TRZ-JPY-SESSION-FADE-MULTI-DEV-001';report=json.loads((base/'report.json').read_text());spec=ROOT/'config/usdjpy_session_range_fade_2017_2019_v1.json';ledgerfile=base/'development-ledger.json'
 if report['spec_sha256']!=sha(spec) or report['ledger_sha256']!=sha(ledgerfile):raise ValueError('stale specification or ledger')
 alltrades=[];checks={}
 for year in (2017,2018,2019):
  data=ROOT/'data/evtradelabs/canonical'/f'USDJPY_{year}_M15.csv'
  if report['data_sha256'][str(year)]!=sha(data):raise ValueError('stale input data')
  with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
  trades,controls=simulate(rows,year);alltrades.extend(trades);reference=report['years'][str(year)]['control_totals_pips'];checks[str(year)]={'controls_match':len(controls)==len(reference) and all(Decimal(a)==Decimal(b) for a,b in zip(controls,reference)),'trades':len(trades),'controls':len(controls)}
 match=alltrades==json.loads(ledgerfile.read_text());ok=match and all(x['controls_match'] for x in checks.values())
 result={'decision':'REPLAY_MATCH' if ok else 'REPLAY_MISMATCH','trade_match':match,'years':checks,'spec_sha256':sha(spec),'data_sha256':report['data_sha256'],'ledger_sha256':sha(ledgerfile),'report_sha256':sha(base/'report.json'),'replay_engine_sha256':sha(Path(__file__)),'limitations':['Separate implementation uses same market data, machine and random generator.','Match is not proof of profitability or broker/account parity.']}
 (base/'independent-replay.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
