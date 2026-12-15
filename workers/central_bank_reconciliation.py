#!/usr/bin/env python3
"""Separate official policy events from conflicting retrospective labels; never pass a news gate."""
import hashlib,json
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run():
 path=ROOT/'evidence/calendar-quality/central-bank-community-crosscheck.json'
 source=json.loads(path.read_text(encoding='utf-8')); entries=[]
 for row in source['comparisons']:
  entries.append({'currency':row['currency'],'event':row['event'],'official_expected_utc':row['expected_utc'],'official_source':row['source'],'official_source_sha256':row['official_record_sha256'],'individual_release_page':row['individual_release_page'],'release_page_cached_or_verified':row['release_page_cached_or_verified'],'community_times_utc':row['snapshot_times'],'crosscheck':row['decision'],'disposition':'MATCHED_STILL_NOT_POINT_IN_TIME' if row['decision']=='MATCH' else 'QUARANTINED_CONFLICT_OR_MISSING','time_basis':'Individual Fed release notice' if row['currency']=='USD' else 'RBA index scheduled-time convention; individual release verification pending'})
 counts=dict(Counter(x['disposition'] for x in entries))
 result={'decision':'RECONCILED_POLICY_COMPARISONS_NEWS_GATE_BLOCKED','crosscheck_sha256':sha(path),'snapshot_sha256':source['snapshot_sha256'],'created_utc':datetime.now(timezone.utc).isoformat(),'counts':counts,'events':entries,'limitations':['Conflicting community timestamps are quarantined, not silently corrected or deleted.','RBA dates and published convention do not prove individual actual release times.','This is only policy-event reconciliation: other events and point-in-time availability are incomplete.','No live, funded or news-filter validation is authorized.']}
 target=ROOT/'evidence/calendar-quality/central-bank-reconciliation.json';target.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
 return {'decision':result['decision'],'counts':counts}
if __name__=='__main__':print(json.dumps(run(),indent=2))
