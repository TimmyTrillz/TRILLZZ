#!/usr/bin/env python3
"""Inventory research files and hashes without certifying completeness."""
import csv,hashlib,json,re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def signature():
 paths=list((ROOT/'data/evtradelabs/canonical').glob('*_M15.csv'))+list((ROOT/'evidence/ev-canonical').glob('*.json'))
 for directory in ('data/histdata/inbox','data/truefx/inbox','data/gap-probes/zenodo'):paths+=list((ROOT/directory).glob('*.zip'))
 paths.append(Path(__file__))
 entries=[(str(p.relative_to(ROOT)),p.stat().st_size,p.stat().st_mtime_ns) for p in sorted(paths)]
 return hashlib.sha256(json.dumps(entries,separators=(',',':')).encode()).hexdigest()
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
 return h.hexdigest()
def run():
 folder=ROOT/'data/evtradelabs/canonical';items=[];summaries=defaultdict(list)
 for path in sorted(folder.glob('*_M15.csv')):
  match=re.fullmatch(r'([A-Z]{6})_(\d{4})_M15\.csv',path.name)
  if not match:continue
  symbol,year=match.group(1),int(match.group(2));proof=ROOT/'evidence/ev-canonical'/f'{symbol}_{year}.json';digest=sha(path);status='MISSING_PROVENANCE';rows=0;gaps=0;last=None;first=None
  try:
   meta=json.loads(proof.read_text());status='HASH_MATCH' if digest==meta.get('canonical_sha256') else 'HASH_MISMATCH'
   with path.open(newline='',encoding='utf-8') as f:
    for row in csv.DictReader(f):
     t=datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00'))
     if t.utcoffset() is None:raise ValueError('timezone missing')
     if first is None:first=t.isoformat()
     if last and t.date()==last.date() and (t-last).total_seconds()>900:gaps+=1
     if last and t<=last:raise ValueError('non-increasing timestamps')
     last=t;rows+=1
  except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:status='INVALID: '+str(exc)
  item={'symbol':symbol,'year':year,'path':str(path.relative_to(ROOT)),'sha256':digest,'provenance':status,'rows':rows,'first_utc':first,'last_utc':last.isoformat() if last else None,'same_day_gap_events':gaps,'provider':'EVTradeLabs canonical; not an independent second source'};items.append(item);summaries[symbol].append(year)
 alternatives=[]
 for directory in ('data/histdata/inbox','data/truefx/inbox','data/gap-probes/zenodo'):
  for p in sorted((ROOT/directory).glob('*.zip')):alternatives.append({'path':str(p.relative_to(ROOT)),'sha256':sha(p),'status':'SOURCE_SEPARATE_REQUIRES_SYMBOL_TIME_QUOTE_SIDE_AND_COVERAGE_REVIEW'})
 result={'decision':'RESEARCH_INVENTORY_NOT_VALIDATED','input_signature':signature(),'files':items,'symbols':{k:{'first_year':min(v),'last_year':max(v),'files':len(v)} for k,v in summaries.items()},'alternative_archives':alternatives,'limitations':['File hash and same-day gap checks do not prove complete sessions, executable ticks or broker parity.','EVTradeLabs files are one source family; additional calendar years are not independent providers.','Alternative archive filenames and hashes do not establish usable coverage or source independence.']}
 out=ROOT/'evidence/data-inventory/research-source-inventory.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n');return {'decision':result['decision'],'files':len(items),'symbols':result['symbols'],'alternative_archives':len(alternatives),'hash_mismatches':sum(i['provenance']!='HASH_MATCH' for i in items)}
def maybe_run():
 path=ROOT/'evidence/data-inventory/research-source-inventory.json'
 if path.exists():
  old=json.loads(path.read_text(encoding='utf-8'))
  if old.get('input_signature')==signature():return {'decision':old['decision'],'files':len(old['files']),'symbols':old['symbols'],'cached':True}
 return run()
if __name__=='__main__':print(json.dumps(run(),indent=2))
