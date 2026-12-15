#!/usr/bin/env python3
"""Validate a versioned, bid/ask data provenance package before research use."""
from __future__ import annotations
import argparse, csv, hashlib, json
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
HEADERS={'timestamp_utc','open_bid','high_bid','low_bid','close_bid','open_ask','high_ask','low_ask','close_ask'}
def sha256(path: Path) -> str:
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()
def main() -> int:
    p=argparse.ArgumentParser(); p.add_argument('package',type=Path); a=p.parse_args()
    pkg=json.loads(a.package.read_text(encoding='utf-8')); problems=[]; verified=[]
    if pkg.get('timezone')!='UTC': problems.append('timezone must be exactly UTC')
    if not pkg.get('news_source'): problems.append('missing timestamped historical news source')
    costs=pkg.get('cost_assumptions',{})
    for key in ('commission_pips','slippage_pips','swap_model'):
        if key not in costs: problems.append(f'missing cost assumption: {key}')
    for item in pkg.get('files',[]):
        path=Path(item.get('path',''))
        if not path.is_absolute(): path=ROOT/path
        if not path.exists(): problems.append(f'missing data file: {item.get("path")}'); continue
        actual=sha256(path)
        if actual != item.get('sha256'): problems.append(f'hash mismatch: {path.name}'); continue
        with path.open(encoding='utf-8',newline='') as f:
            reader=csv.DictReader(f); fields=set(reader.fieldnames or [])
            if not HEADERS.issubset(fields): problems.append(f'bad bid/ask header: {path.name}'); continue
            prior=''; rows=0
            for row in reader:
                stamp=row['timestamp_utc']; rows+=1
                if not stamp.endswith('Z') or (prior and stamp<=prior): problems.append(f'non-UTC or non-monotonic timestamp: {path.name}'); break
                prior=stamp
        verified.append({'path':str(path),'sha256':actual,'rows_checked':rows})
    if not verified: problems.append('no verified canonical bid/ask files')
    result={'timestamp':datetime.now(timezone.utc).isoformat(),'candidate_id':pkg.get('candidate_id'),'decision':'PASS' if not problems else 'NO_GO','verified_files':verified,'problems':problems,'timezone':'UTC','live_trading':False,'demo_orders':False,'broker_access':False}
    out=ROOT/'evidence'/'provenance'/f"{pkg.get('candidate_id','unknown')}.json"; out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2)); return 0 if not problems else 1
if __name__=='__main__': raise SystemExit(main())
