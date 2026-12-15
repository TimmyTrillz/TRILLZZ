#!/usr/bin/env python3
"""Explain one fixed development ledger; volatility buckets are retrospective."""
import csv,hashlib,json,statistics
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run():
 base=ROOT/'evidence/research-candidates/TRZ-CLOSE-CHANNEL-DEV-001';report=json.loads((base/'report.json').read_text());proof=json.loads((base/'independent-replay.json').read_text());data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv';ledgerfile=base/'development-ledger.json'
 if report['data_sha256']!=sha(data) or report['ledger_sha256']!=sha(ledgerfile) or proof.get('report_sha256')!=sha(base/'report.json') or proof.get('decision')!='REPLAY_MATCH':raise ValueError('current independently replayed data required')
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 bytime={x['timestamp_utc']:i for i,x in enumerate(rows)};trades=json.loads(ledgerfile.read_text());items=[]
 for trade in trades:
  idx=bytime[trade['entry_utc']];window=rows[idx-20:idx]
  if len(window)!=20:raise ValueError('missing lookback')
  vol=(max(Decimal(x['bid_high']) for x in window)-min(Decimal(x['bid_low']) for x in window))/Decimal('0.0001')
  items.append({'side':trade['side'],'month':trade['entry_utc'][:7],'volatility_pips':float(vol),'net':Decimal(trade['net_pips'])})
 median=statistics.median(x['volatility_pips'] for x in items) if items else None
 def aggregate(key):
  groups=defaultdict(list)
  for item in items:groups[key(item)].append(item['net'])
  return [{'bucket':k,'trades':len(v),'net_pips':str(sum(v,Decimal(0))),'expectancy_pips':str(sum(v,Decimal(0))/len(v))} for k,v in sorted(groups.items())]
 result={'decision':'DEVELOPMENT_ONLY_DIAGNOSTIC','ledger_sha256':sha(ledgerfile),'data_sha256':sha(data),'volatility_definition':'Range from highest bid high to lowest bid low over the 20 completed M15 bars before entry, in pips.','volatility_median_pips':median,'by_direction':aggregate(lambda x:x['side']),'by_month':aggregate(lambda x:x['month']),'by_volatility':aggregate(lambda x:'at_or_below_median' if x['volatility_pips']<=median else 'above_median'),'limitations':['Retrospective median is computed from all observed trades, so it cannot be used as a point-in-time signal.','Buckets are small and correlated; associations do not establish causality or edge.','2020 data has unresolved source gaps and costs are assumptions.']}
 (base/'loss-diagnostic.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
