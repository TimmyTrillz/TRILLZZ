#!/usr/bin/env python3
"""Free-source failover router: rotate data routes without weakening validation."""
from __future__ import annotations
import csv,json
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def read(path): return json.loads(path.read_text(encoding='utf-8'))
def write(path,value):
 path.parent.mkdir(parents=True,exist_ok=True)
 path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
def coverage(route, pairs, minimum_years):
 """A local file is not validation-ready merely because it exists.

 Require each approved pair to span the configured years using canonical UTC
 bid/ask bars.  This deliberately keeps a one-month TrueFX seed quarantined.
 """
 if route.get('kind')!='local_watch': return {'ready':False,'reason':'not a local canonical package','pairs':{}}
 folder=ROOT/route['path']
 if not folder.exists(): return {'ready':False,'reason':'folder missing','pairs':{}}
 if not pairs:
  # Raw downloads are not evidence.  A calendar becomes available only after a
  # collector has normalized it into a declared JSON/CSV package outside raw/.
  packages=[p for p in folder.rglob('*') if p.is_file() and 'raw' not in p.relative_to(folder).parts and p.suffix.lower() in {'.json','.csv'}]
  return {'ready':False,'research_available':bool(packages),'reason':'Calendar files exist but candidate-specific point-in-time coverage has not been independently verified.' if packages else 'calendar package missing','pairs':{}}
 ranges={}
 for path in folder.rglob('*.csv'):
  symbol=path.name.upper()[:6]
  if symbol not in pairs: continue
  try:
   with path.open(encoding='utf-8',newline='') as f:
    rows=csv.DictReader(f); first=next(rows,None); last=first
    for row in rows:last=row
   if not first or not last or 'timestamp_utc' not in first: continue
   start=datetime.fromisoformat(first['timestamp_utc'].replace('Z','+00:00'));end=datetime.fromisoformat(last['timestamp_utc'].replace('Z','+00:00'))
   old=ranges.get(symbol);ranges[symbol]=(min(start,old[0]),max(end,old[1])) if old else (start,end)
  except (OSError,UnicodeError,ValueError,csv.Error): continue
 details={symbol:{'first_utc':start.isoformat(),'last_utc':end.isoformat(),'years':round((end-start).days/365.25,3)} for symbol,(start,end) in ranges.items()}
 ready=all(symbol in ranges and (ranges[symbol][1]-ranges[symbol][0]).days>=minimum_years*365 for symbol in pairs)
 return {'ready':ready,'reason':None if ready else 'coverage below required multi-year span','pairs':details}
def acquisition_states():
 routes={}
 for path,route in [('free-pilot.json','dukascopy_public_archive'),('histdata-pilot.json','histdata_generic_ascii_tick')]:
  record=ROOT/'evidence'/'data-acquisition'/path
  if record.exists():
   value=read(record);routes[route]=value.get('status')
   if route=='dukascopy_public_archive': routes['dukascopy_pilot_canonical_bid_ask']=value.get('status')
 for record in (ROOT/'evidence'/'data-acquisition').glob('mt5-history-probe-*.json'):
  value=read(record)
  # A zero-tick answer can simply mean a weekend or market holiday.  Retire the
  # route only after a bounded *trading-day* probe says the source failed.
  if value.get('source')=='mt5_existing_history_export' and value.get('decision')=='SOURCE_ROUTE_FAILED_ON_TRADING_DAY':
   routes['mt5_existing_history_export']='SOURCE_ROUTE_FAILED'
 return routes
def main():
 cfg=read(ROOT/'config'/'data-sources.json'); now=datetime.now(timezone.utc).isoformat(); records=[]
 price_routes=cfg['price']['validation_routes']; calendar_routes=cfg['calendar']['validation_routes']; acquisition=acquisition_states()
 for demand_path in sorted((ROOT/'evidence'/'data-demands').glob('DISC-*.json')):
  demand=read(demand_path); candidate=demand['candidate_id']
  price_coverage={r['id']:coverage(r,cfg['price']['approved_pairs'],cfg['price']['minimum_years']) for r in price_routes}
  price_ready=[route_id for route_id,result in price_coverage.items() if result.get('ready')]
  calendar_ready=[r['id'] for r in calendar_routes if coverage(r,[],1).get('ready')]
  next_price=next((r for r in price_routes if r['id'] not in price_ready and acquisition.get(r['id'])!='SOURCE_ROUTE_FAILED'),None)
  next_calendar=next((r for r in calendar_routes if r['id'] not in calendar_ready),None)
  state='READY_FOR_PROVENANCE' if price_ready and calendar_ready else 'SOURCE_ROTATION_ACTIVE'
  plan={
   'timestamp':now,'candidate_id':candidate,'state':state,
   'validated_price_routes_found':price_ready,'validated_calendar_routes_found':calendar_ready,
   'price_coverage':price_coverage,
   'acquisition_route_states':acquisition,
   'next_free_price_route':next_price,'next_free_calendar_route':next_calendar,
   'research_only_price_routes':cfg['price']['research_routes'],
   'retry_schedule_hours':cfg['failover_policy']['retry_hours'],
   'actions':(['Run provenance gate.'] if state=='READY_FOR_PROVENANCE' else [
    'Keep candidate quarantined from empirical promotion.',
    'Try the next free route automatically when a collector is available.',
    'Keep distinct strategy-family discovery and audits running in parallel.'
   ]),
   'hard_guards':{
    'no_paid_provider':True,'no_broker_login':True,'no_synthetic_market_data':True,
    'research_ohlc_cannot_validate_execution':True,'live_trading':False
   }
  }
  write(ROOT/'evidence'/'data-failover'/f'{candidate}.json',plan); records.append(plan)
 write(ROOT/'evidence'/'runtime'/'data-failover.json',{'timestamp':now,'mode':'free_source_failover','candidates':records})
 print(json.dumps({'candidates':len(records),'mode':'free_source_failover'}))
if __name__=='__main__': main()
