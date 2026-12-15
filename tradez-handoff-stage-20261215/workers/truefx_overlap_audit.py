#!/usr/bin/env python3
"""Find candidate trade-window overlap with locally available TrueFX tick files."""
import hashlib,json
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run():
 specs={}
 for root in (ROOT/'queue/research-specs',ROOT/'config'):
  for path in root.glob('*.json'):
   try:
    item=json.loads(path.read_text(encoding='utf-8'));cid=item.get('candidate_id');symbol=item.get('symbol',item.get('pair'))
    if cid and symbol:specs[(cid,sha(path))]=symbol
   except (OSError,ValueError,TypeError):continue
 archives=[]
 for archive in sorted((ROOT/'data/truefx/inbox').glob('*.zip')):
  name=archive.stem;bits=name.split('-')
  if len(bits)!=3:continue
  symbol,year,month=bits;proof=ROOT/'evidence/truefx-data-ingest'/(symbol+'_'+name+'.json')
  try:
   meta=json.loads(proof.read_text());provenance=meta.get('source_sha256')==sha(archive) and meta.get('symbol')==symbol
  except (OSError,ValueError):provenance=False
  archives.append({'symbol':symbol,'month':f'{year}-{month}','archive_sha256':sha(archive),'archive':str(archive.relative_to(ROOT)),'ingestion_hash_match':provenance,'candidates':[]})
 for reportfile in (ROOT/'evidence/research-candidates').rglob('report.json'):
  try:
   report=json.loads(reportfile.read_text());symbol=specs.get((report['candidate_id'],report['spec_sha256']))
   if not symbol:continue
   for ledger in reportfile.parent.glob('*ledger.json'):
    rows=json.loads(ledger.read_text())
    for source in archives:
     if source['symbol']!=symbol:continue
     windows=[x for x in rows if str(x.get('entry_utc','')).startswith(source['month']) and str(x.get('exit_utc','')).startswith(source['month'])]
     if windows:source['candidates'].append({'candidate_id':report['candidate_id'],'ledger':str(ledger.relative_to(ROOT)),'ledger_sha256':sha(ledger),'windows':len(windows),'status':'CANDIDATE_OVERLAP_REQUIRES_REPLAY_AND_SOURCE_REVIEW'})
  except (OSError,ValueError,TypeError,KeyError):continue
 result={'decision':'TRUEFX_OVERLAP_RESEARCH_ONLY','archives':archives,'limitations':['Date overlap and local hash alone do not establish quote availability for each trade, source independence, or broker parity.','Candidate metadata and ledger validity require separate replay before any fill is accepted.','TrueFX prices are indicative and the actual source of the local user-downloaded file is not independently authenticated.']}
 out=ROOT/'evidence/data-inventory/truefx-overlap-audit.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n');return {'decision':result['decision'],'archives':len(archives),'overlapping_candidates':sum(len(x['candidates']) for x in archives)}
if __name__=='__main__':print(json.dumps(run(),indent=2))
