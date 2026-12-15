#!/usr/bin/env python3
"""Compare retrospective calendar entries with partial official policy inventories."""
import hashlib,json
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
from calendar_quality import compare_anchor
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run():
 snapshot=ROOT/'data/calendar/forex_factory_historical_2007_2025.json'
 rba=ROOT/'data/calendar/official/rba-policy-inventory-2020-2021.json'
 fed=ROOT/'data/calendar/official/fed-statements-2020-2021.json'
 events=json.loads(snapshot.read_text(encoding='utf-8'));comparisons=[]
 for path,names in ((rba,('Cash Rate','RBA Rate Statement')),(fed,('FOMC Statement',))):
  official=json.loads(path.read_text(encoding='utf-8'))
  for row in official['events']:
   for name in names:
    item=compare_anchor(events,{'currency':row['currency'],'event':name,'expected_utc':row['timestamp_utc'],'source':row['source']})
    item['decision']='MISSING' if not item['snapshot_times'] else item['decision']
    item['official_record_sha256']=row['source_sha256'];item['individual_release_page']=row.get('release_page',row['source']);item['release_page_cached_or_verified']=row.get('release_page_cached_or_verified',True);comparisons.append(item)
 counts=dict(Counter(x['decision'] for x in comparisons))
 result={'decision':'PARTIAL_POLICY_CROSSCHECK_NEWS_GATE_BLOCKED','snapshot_sha256':sha(snapshot),'rba_inventory_sha256':sha(rba),'fed_inventory_sha256':sha(fed),'timestamp':datetime.now(timezone.utc).isoformat(),'counts':counts,'comparisons':comparisons,'limitations':['RBA index-based times are scheduled time assumptions, not individual release verification.','Comparison uses exact event label and a one-day matching window; missing labels and duplicate events need review.','Other event categories, point-in-time availability and archive completeness are not established.','Crosscheck never alters the historical calendar or passes the news gate.']}
 target=ROOT/'evidence/calendar-quality/central-bank-community-crosscheck.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
 return {'decision':result['decision'],'counts':counts,'comparisons':len(comparisons)}
if __name__=='__main__':print(json.dumps(run(),indent=2))
