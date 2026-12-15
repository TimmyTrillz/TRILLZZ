#!/usr/bin/env python3
"""Independent fixed-rule development replay; no import of research engine."""
import csv,hashlib,json
from datetime import datetime,timedelta
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def timestamp(row):
 t=datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00'))
 if t.utcoffset()!=timedelta(0):raise ValueError('UTC required')
 return t
def replay_rows(rows):
 out=[];last=None;daily={};unit=Decimal('0.0001');slip=Decimal('0.8')*unit
 for idx in range(20,len(rows)-7):
  now=timestamp(rows[idx]);session=(now-timedelta(hours=1)).date()
  if now.year!=2020 or now.weekday()>=5 or now.hour not in (3,4,5) or daily.get(session,Decimal(0))<=-150:continue
  if last is not None and (now-last)<timedelta(minutes=225):continue
  recent=rows[idx-20:idx];times=[timestamp(x) for x in recent]+[now]
  if any((b-a).total_seconds()!=900 for a,b in zip(times,times[1:])):continue
  closes=[Decimal(x['bid_close']) for x in recent];average=sum(closes,Decimal(0))/Decimal(20);sigma=(sum(((x-average)**2 for x in closes),Decimal(0))/Decimal(20)).sqrt()
  ranges=[Decimal(x['bid_high'])-Decimal(x['bid_low']) for x in recent[-3:]]
  if sigma==0 or sigma*4>=Decimal('0.004') or not ranges[0]>ranges[1]>ranges[2]:continue
  direction='short' if closes[-1]>average+sigma*Decimal('2.5') else 'long' if closes[-1]<average-sigma*Decimal('2.5') else None
  if not direction:continue
  sign=1 if direction=='long' else -1;opened=Decimal(rows[idx]['ask_open' if sign==1 else 'bid_open'])+sign*slip
  for k in range(1,7):
   j=idx+k;when=timestamp(rows[j])
   if when!=now+timedelta(minutes=15*k):raise ValueError('missing bar during open position')
   price=Decimal(rows[j]['bid_open' if sign==1 else 'ask_open']);move=(price-opened)*sign/unit
   if move<=-50:reason='stop_at_open'
   elif move>=35:reason='target_at_open'
   else:
    history=[Decimal(x['bid_close']) for x in rows[j-20:j]];mean=sum(history,Decimal(0))/20
    if (sign==1 and history[-1]>=mean) or (sign==-1 and history[-1]<=mean):reason='mean_cross_at_open'
    elif k==6:reason='time_exit'
    else:continue
   closed=price-sign*slip;net=(closed-opened)*sign/unit-Decimal('1.2');last=when;date=(last-timedelta(hours=1)).date();daily[date]=daily.get(date,Decimal(0))+net
   out.append({'entry_utc':rows[idx]['timestamp_utc'],'exit_utc':rows[j]['timestamp_utc'],'side':direction,'entry':str(opened),'exit':str(closed),'net_pips':str(net),'exit_reason':reason});break
 return out
def run():
 folder=ROOT/'evidence/research-candidates/HYP-FX-0001-FORMAL-V1';report=json.loads((folder/'report.json').read_text());spec=ROOT/'config/hyp_fx_0001_formal_v1.json';data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';ledger=folder/'development-ledger.json'
 for key,path in [('spec_sha256',spec),('data_sha256',data),('ledger_sha256',ledger)]:
  if report[key]!=sha(path):raise ValueError('stale '+key)
 with data.open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
 actual=replay_rows(rows);expected=json.loads(ledger.read_text());matched=actual==expected
 result={'decision':'REPLAY_MATCH' if matched else 'REPLAY_MISMATCH','actual_trades':len(actual),'expected_trades':len(expected),'spec_sha256':sha(spec),'data_sha256':sha(data),'ledger_sha256':sha(ledger),'replay_engine_sha256':sha(Path(__file__)),'limitations':['Same source and machine; independent code is not independent data.','Zero trades, if present, cannot validate trade execution or show a profitable edge.']}
 (folder/'independent-replay.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
