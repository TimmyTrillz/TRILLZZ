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
  if path.exists():demands.append(read(path));continue
  calendar_ready=configured_key(cfg['calendar']['environment_key'])
  demand={'timestamp':datetime.now(timezone.utc).isoformat(),'candidate_id':candidate,'decision':'WAITING_FOR_DATA_PROVIDER','price_source':cfg['price']['primary'],'price_requirement':f"{cfg['price']['minimum_years']} years of separate bid/ask history for {', '.join(cfg['price']['approved_pairs'])}",'secondary_validation':cfg['price']['secondary_validation'],'calendar_source':cfg['calendar']['primary'] if calendar_ready else cfg['calendar']['fallback'],'calendar_api_configured':calendar_ready,'next_automatic_action':'Run provenance gate immediately after approved raw price and calendar files arrive.','blocked_actions':['No provider sign-up','No paid purchase','No credential creation','No broker login'],'live_trading':False,'demo_orders':False,'broker_access':False}
  path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(demand,indent=2)+'\n',encoding='utf-8');demands.append(demand);created.append(candidate)
 output={'timestamp':datetime.now(timezone.utc).isoformat(),'created':created,'demands':demands,'automatic_purchase':False}
 target=ROOT/'evidence'/'runtime'/'data-orchestrator.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8');print(json.dumps(output,indent=2))
if __name__=='__main__':main()
