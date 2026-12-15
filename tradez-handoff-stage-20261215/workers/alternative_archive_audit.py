#!/usr/bin/env python3
"""Inventory six external archives without claiming independent executable coverage."""
import hashlib,json,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def run():
 inventory=json.loads((ROOT/'evidence/data-inventory/research-source-inventory.json').read_text());results=[]
 for item in inventory['alternative_archives']:
  path=ROOT/item['path'];digest=sha(path);record={'path':item['path'],'sha256':digest,'inventory_hash_match':digest==item['sha256'],'decision':'RESEARCH_ONLY_REQUIRES_COVERAGE_REVIEW'}
  try:
   if not record['inventory_hash_match']:raise ValueError('inventory hash mismatch')
   with zipfile.ZipFile(path) as z:
    names=[n for n in z.namelist() if not n.startswith('__MACOSX/') and n.lower().endswith(('.csv','.txt'))];record['members']=names
    if 'histdata' in item['path'].lower() or 'truefx' in item['path'].lower():
     csvnames=[n for n in names if n.lower().endswith('.csv')]
     if len(csvnames)!=1:raise ValueError('expected one csv')
     first=None;last=None;count=0
     with z.open(csvnames[0]) as f:
      for line in f:
       if not first:first=line.decode('utf-8').strip()
       last=line.decode('utf-8').strip();count+=1
     record.update({'rows':count,'first_row':first,'last_row':last,'quote_fields':'bid and ask per recorded ingestion schema','timestamp_basis':'fixed EST UTC-05 per HistData ingestion' if 'histdata' in item['path'].lower() else 'UTC per recorded TrueFX user-download ingestion','provenance':'local archive hash and prior ingestion; upstream identity and broker equivalence not independently established','provider_documentation':'https://www.histdata.com/f-a-q/data-files-detailed-specification/' if 'histdata' in item['path'].lower() else 'https://www.truefx.com/truefx-market-data-faq/','provider_limitations':'HistData documents fixed EST and bid/ask fields; upstream liquidity lineage unknown' if 'histdata' in item['path'].lower() else 'TrueFX describes aggregated indicative, non-executable prices; local archive origin and historical timezone not independently authenticated'})
     if 'histdata' in item['path'].lower():
      proof=ROOT/'evidence/histdata-data-ingest'/('AUDUSD_'+path.stem+'.json')
     else:proof=ROOT/'evidence/truefx-data-ingest'/((path.stem.split('-')[0]+'_'+path.stem)+'.json')
     parsed=json.loads(proof.read_text());record['ingestion_hash_match']=parsed.get('source_sha256')==digest;record['symbol']=parsed.get('symbol');record['ingestion_ticks']=parsed.get('ticks');record['ingestion_row_count_match']=parsed.get('ticks')==count
    else:
     record.update({'quote_fields':'single price OHLC columns; no bid/ask columns','timestamp_basis':'not independently established','provenance':'Zenodo checksum-verified dataset; upstream feed and quote side not established','decision':'NOT_EXECUTABLE_BID_ASK_SOURCE'})
     record['symbols']=[Path(n).name.split('_')[0].split('.')[0].upper() for n in names]
  except (OSError,ValueError,KeyError,zipfile.BadZipFile,json.JSONDecodeError) as exc:record.update({'decision':'BLOCKED','reason':str(exc)})
  results.append(record)
 result={'decision':'PARTIAL_ARCHIVE_AUDIT_RESEARCH_ONLY','inventory_sha256':sha(ROOT/'evidence/data-inventory/research-source-inventory.json'),'engine_sha256':sha(Path(__file__)),'archives':results,'limitations':['CSV full pass checks ZIP CRC, row count and endpoint examples; this audit does not independently revalidate every price or prove complete trading sessions.','Prior ingestion assertions and filenames are not independent broker parity.','Zenodo members are inventoried but their full contents are not rescanned by this audit.']}
 out=ROOT/'evidence/data-inventory/alternative-archive-audit.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n');return {'decision':result['decision'],'archives':len(results),'blocked':sum(x['decision']=='BLOCKED' for x in results)}
def maybe_run():
 out=ROOT/'evidence/data-inventory/alternative-archive-audit.json';inventory=ROOT/'evidence/data-inventory/research-source-inventory.json'
 if out.exists():
  old=json.loads(out.read_text(encoding='utf-8'))
  if old.get('inventory_sha256')==sha(inventory) and old.get('engine_sha256')==sha(Path(__file__)):return {'decision':old['decision'],'archives':len(old['archives']),'cached':True}
 return run()
if __name__=='__main__':print(json.dumps(run(),indent=2))
