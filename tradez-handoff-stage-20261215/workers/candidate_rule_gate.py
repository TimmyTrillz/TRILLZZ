#!/usr/bin/env python3
"""Conservative machine-checkable gate for existing natural-language candidates."""
import hashlib, json, re, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def check(path):
    raw = path.read_bytes()
    doc = json.loads(raw)
    c = doc.get('candidate', {})
    findings = []
    session = str(c.get('session_clock', '')).lower()
    news = str(c.get('news_policy', '')).lower()
    sample = str(c.get('sample_split', '')).lower()
    if re.search(r'60 minutes pre/post', session) and re.search(r'60 minutes before and 30 minutes after', news):
        findings.append('Conflicting news exclusion windows: 60/60 versus 60/30 minutes.')
    if 'frozen after is analysis' in sample:
        findings.append('Rules reportedly frozen after in-sample analysis; preregistration timing must be independently established.')
    if not isinstance(c.get('parameters'), dict) or not isinstance(c.get('execution_rules'), dict):
        findings.append('No machine-readable frozen parameters and execution rules; prose cannot safely drive deterministic execution.')
    record = {'candidate_id':c.get('candidate_id'), 'source_sha256':hashlib.sha256(raw).hexdigest(), 'timestamp':datetime.now(timezone.utc).isoformat(), 'decision':'BLOCKED' if findings else 'ELIGIBLE_FOR_IMPLEMENTATION_REVIEW', 'findings':findings, 'live_trading':False}
    target=ROOT/'evidence'/'candidate-rule-gates'/f"{doc.get('task_id','unknown')}.json"
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8')
    return record

if __name__ == '__main__':
    result=check(Path(sys.argv[1])); print(json.dumps(result,indent=2)); sys.exit(1 if result['decision']=='BLOCKED' else 0)
