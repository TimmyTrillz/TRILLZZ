#!/usr/bin/env python3
"""Reconstruct source-separated M15 failed-breakout signals from raw HistData ticks."""
import csv,hashlib,io,json,zipfile
from collections import Counter
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def aggregate(archive):
 bars={};last=None;count=0
 with zipfile.ZipFile(archive) as z:
  names=[x for x in z.namelist() if x.lower().endswith('.csv')]
  if len(names)!=1:raise ValueError('unexpected archive')
  with io.TextIOWrapper(z.open(names[0]),encoding='utf-8',newline='') as f:
   for row in csv.reader(f):
    if len(row)!=4:raise ValueError('unexpected tick schema')
    t=(datetime.strptime(row[0].strip(),'%Y%m%d %H%M%S%f')+timedelta(hours=5)).replace(tzinfo=timezone.utc);bid=Decimal(row[1]);ask=Decimal(row[2])
    if last is not None and t<last:raise ValueError('out-of-order ticks')
    if not bid.is_finite() or not ask.is_finite() or bid<=0 or ask<bid:raise ValueError('invalid bid/ask')
    last=t;key=t.replace(minute=t.minute//15*15,second=0,microsecond=0)
    if key not in bars:bars[key]={'high':bid,'low':bid,'close':bid}
    else:bars[key]['high']=max(bars[key]['high'],bid);bars[key]['low']=min(bars[key]['low'],bid);bars[key]['close']=bid
    count+=1
 return bars,count
def signal(bars,t):
 needed=[t+timedelta(minutes=15*j) for j in range(-5,5)]
 if any(x not in bars for x in needed):return 'MISSING_BARS'
 old=[bars[x] for x in needed[:4]];trigger=bars[needed[4]];high=max(x['high'] for x in old);low=min(x['low'] for x in old);upper=trigger['high']>high and trigger['close']<high;lower=trigger['low']<low and trigger['close']>low
 return 'short' if upper and not lower else 'long' if lower and not upper else 'none'
def run():
 archive=ROOT/'data/histdata/inbox/HISTDATA_COM_ASCII_AUDUSD_T_202012.zip';provenance=json.loads((ROOT/'evidence/histdata-data-ingest/AUDUSD_HISTDATA_COM_ASCII_AUDUSD_T_202012.json').read_text());base=ROOT/'evidence/research-candidates/TRZ-FAILED-BREAK-DEV-001';report=json.loads((base/'report.json').read_text());proof=json.loads((base/'independent-replay.json').read_text());data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';spec=ROOT/'config/failed_break_fade_dev_v1.json';ledger=base/'development-ledger.json';tickproof=base/'histdata-time-replay.json'
 if sha(archive)!=provenance['source_sha256'] or sha(data)!=report['data_sha256'] or sha(spec)!=report['spec_sha256'] or sha(ledger)!=report['ledger_sha256'] or proof.get('decision')!='REPLAY_MATCH' or proof.get('report_sha256')!=sha(base/'report.json'):raise ValueError('stale source or replay evidence')
 hist,count=aggregate(archive);ev={}
 with data.open(newline='',encoding='utf-8') as f:
  for x in csv.DictReader(f):
   t=datetime.fromisoformat(x['timestamp_utc'].replace('Z','+00:00'))
   if t.month==12:ev[t]={'high':Decimal(x['bid_high']),'low':Decimal(x['bid_low']),'close':Decimal(x['bid_close'])}
 tick_result=json.loads(tickproof.read_text()) if tickproof.exists() else {};by_signal={datetime.fromisoformat(x['signal_entry_utc'].replace('Z','+00:00')):x for x in tick_result.get('results',[])}
 dates=sorted(t for t in set(hist)|set(ev) if t.year==2020 and t.month==12 and t.weekday()<5 and t.hour==8 and t.minute==0);comparisons=[]
 for t in dates:
  a=signal(ev,t);b=signal(hist,t);match=a==b and a!='MISSING_BARS';item={'entry_utc':t.isoformat(),'ev_signal':a,'histdata_signal':b,'decision':'SIGNAL_MATCH' if match else 'INSUFFICIENT_DATA' if 'MISSING_BARS' in (a,b) else 'SIGNAL_MISMATCH'}
  if t in by_signal:item['prior_tick_fill_probe']={'decision':by_signal[t]['decision'],'tick_net_pips':by_signal[t].get('tick_net_pips'),'applies_to_both_sources':match and a in ('long','short')}
  comparisons.append(item)
 result={'decision':'SOURCE_SEPARATED_SIGNAL_RESEARCH_ONLY_NO_GO','tick_archive_sha256':sha(archive),'ev_data_sha256':sha(data),'spec_sha256':sha(spec),'bar_report_sha256':sha(base/'report.json'),'tick_fill_probe_sha256':sha(tickproof) if tickproof.exists() else None,'engine_sha256':sha(Path(__file__)),'ticks_read':count,'reconstructed_bars':len(hist),'counts':dict(Counter(x['decision'] for x in comparisons)),'comparisons':comparisons,'limitations':['Independent signal reconstruction uses source-separated data, but underlying liquidity-provider independence is not established.','A nonempty 15-minute bar does not prove complete ticks within it.','Comparisons cover December 2020 only, not an untouched holdout or funded-account rules.','Tick-fill probes are valid for both sources only when signal direction matches.']}
 (base/'histdata-signal-crosscheck.json').write_text(json.dumps(result,indent=2)+'\n');return {'decision':result['decision'],'ticks':count,'bars':len(hist),'counts':result['counts']}
if __name__=='__main__':print(json.dumps(run(),indent=2))
