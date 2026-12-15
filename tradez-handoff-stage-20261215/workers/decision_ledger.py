#!/usr/bin/env python3
"""Append-only decision record generator for reviewer outcomes."""
from __future__ import annotations
import argparse, hashlib, json, re
from datetime import datetime, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path: Path)->str:
    return hashlib.sha256(path.read_bytes()).hexdigest()
def text(record:dict)->str:
    return ''.join(x.get('text','') for x in record.get('response',{}).get('content',[]) if x.get('type')=='text')
def main()->int:
    p=argparse.ArgumentParser();p.add_argument('review',type=Path);p.add_argument('candidate',type=Path);a=p.parse_args()
    review=json.loads(a.review.read_text(encoding='utf-8')); candidate=json.loads(a.candidate.read_text(encoding='utf-8'))
    body=text(review); match=re.search(r'decision:\s*`?([a-z_ -]+)',body,re.I)
    fallback=re.search(r'\b(BLOCKED|NO-GO|REJECTED|CONTINUE)\b',body,re.I)
    verdict=(match.group(1).strip().upper() if match else fallback.group(1).upper() if fallback else 'REVIEW_CAPTURED')
    target=ROOT/'registry'/'decision-ledger.json'; ledger=json.loads(target.read_text(encoding='utf-8')) if target.exists() else {'decisions':[]}
    entry={'candidate_id':candidate.get('candidate',{}).get('candidate_id',candidate.get('task_id')),'task_id':candidate.get('task_id'),'timestamp':datetime.now(timezone.utc).isoformat(),'review_verdict':verdict,'review_path':str(a.review.resolve().relative_to(ROOT)),'review_sha256':sha(a.review),'candidate_path':str(a.candidate.resolve().relative_to(ROOT)),'candidate_sha256':sha(a.candidate),'decision':'NO-GO — evidence incomplete' if verdict in {'BLOCKED','REJECTED','NO-GO'} else 'RESEARCH-ONLY — further gate required','live_trading':False,'demo_orders':False,'broker_access':False}
    ledger['decisions']=[x for x in ledger['decisions'] if x.get('review_sha256')!=entry['review_sha256']]
    ledger['decisions'].append(entry)
    target.write_text(json.dumps(ledger,indent=2)+'\n',encoding='utf-8'); print(json.dumps(entry,indent=2)); return 0
if __name__=='__main__':raise SystemExit(main())
