#!/usr/bin/env python3
"""Create source-locked data demands for candidates ready for implementation review."""
from __future__ import annotations
import json,os
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def configured_key(name):
 value=os.environ.get(name)
 if value:return True
 if os.name=='nt':
  try:
   import winreg
   with winreg.OpenKey(winreg.HKEY_CURRENT_USER,'Environment') as key:return bool(winreg.QueryValueEx(key,name)[0])
  except (FileNotFoundError,OSError):return False
 return False
def main():
 cfg=read(ROOT/'config'/'data-sources.json'); created=[]; demands=[]
 for contract in (ROOT/'evidence'/'adapter-contracts').glob('DISC-*.json'):
  c=read(contract)
  if c.get('decision')!='READY_FOR_CODE_REVIEW':continue
  candidate=c.get('candidate_id') or contract.stem; path=ROOT/'evidence'/'data-demands'/f'{candidate}.json'
  if path.exists():
   existing=read(path)
   # Migrate pre-failover demands in place; these are routing records, never evidence.
   if existing.get('decision')=='WAITING_FOR_DATA_PROVIDER':
    existing.update({'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'SOURCE_ROTATION_ACTIVE','price_routes':cfg['price']['validation_routes'],'research_only_price_routes':cfg['price']['research_routes'],'calendar_routes':cfg['calendar']['validation_routes'],'next_automatic_action':'Run the free-source failover router; provenance starts only when canonical data arrives.','blocked_actions':['No provider sign-up','No paid purchase','No credential creation','No broker login','No synthetic gap filling']})
    for obsolete in ('price_source','secondary_validation','calendar_source','calendar_api_configured'):
     existing.pop(obsolete,None)
    path.write_text(json.dumps(existing,indent=2)+'\n',encoding='utf-8')
   demands.append(existing);continue
  optional_calendar=cfg['calendar'].get('optional_routes',[])
  calendar_ready=any(configured_key(route['environment_key']) for route in optional_calendar if route.get('environment_key'))
  demand={'timestamp':datetime.now(timezone.utc).isoformat(),'candidate_id':candidate,'decision':'SOURCE_ROTATION_ACTIVE','price_routes':cfg['price']['validation_routes'],'price_requirement':f"{cfg['price']['minimum_years']} years of separate bid/ask history for {', '.join(cfg['price']['approved_pairs'])}",'research_only_price_routes':cfg['price']['research_routes'],'calendar_routes':cfg['calendar']['validation_routes'],'optional_calendar_api_configured':calendar_ready,'next_automatic_action':'Run the free-source failover router; provenance starts only when a canonical price package and timestamped calendar package are present.','blocked_actions':['No provider sign-up','No paid purchase','No credential creation','No broker login','No synthetic gap filling'],'live_trading':False,'demo_orders':False,'broker_access':False}
  path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(demand,indent=2)+'\n',encoding='utf-8');demands.append(demand);created.append(candidate)
 output={'timestamp':datetime.now(timezone.utc).isoformat(),'created':created,'demands':demands,'automatic_purchase':False}
 target=ROOT/'evidence'/'runtime'/'data-orchestrator.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8');print(json.dumps(output,indent=2))
if __name__=='__main__':main()
