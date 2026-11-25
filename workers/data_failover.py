#!/usr/bin/env python3
"""Free-source failover router: rotate data routes without weakening validation."""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def read(path): return json.loads(path.read_text(encoding='utf-8'))
def write(path,value):
 path.parent.mkdir(parents=True,exist_ok=True)
 path.write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
def available(route):
 if route.get('kind')!='local_watch': return False
 folder=ROOT/route['path']
 return folder.exists() and any(p.is_file() for p in folder.rglob('*'))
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
  price_ready=[r['id'] for r in price_routes if available(r)]
  calendar_ready=[r['id'] for r in calendar_routes if available(r)]
  next_price=next((r for r in price_routes if r['id'] not in price_ready and acquisition.get(r['id'])!='SOURCE_ROUTE_FAILED'),None)
  next_calendar=next((r for r in calendar_routes if r['id'] not in calendar_ready),None)
  state='READY_FOR_PROVENANCE' if price_ready and calendar_ready else 'SOURCE_ROTATION_ACTIVE'
  plan={
   'timestamp':now,'candidate_id':candidate,'state':state,
   'validated_price_routes_found':price_ready,'validated_calendar_routes_found':calendar_ready,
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
