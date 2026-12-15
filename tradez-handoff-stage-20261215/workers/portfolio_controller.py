#!/usr/bin/env python3
"""Derive an honest multi-route portfolio state from immutable evidence records."""
from __future__ import annotations
import json,re
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
 tracks_by_task={}
 for p in sorted((ROOT/'evidence'/'discovery').glob('*-result-v*.json')):
  d=read(p); candidate=d.get('candidate',{}); task=d.get('task_id'); review=ROOT/'evidence'/'controller'/'review'/f'{task}-review.json'
  audit=list((ROOT/'evidence'/'audits').glob(f'*{task}*.json'))
  state='HYPOTHESIS'
  if review.exists():
   review_text=''.join(x.get('text','') for x in read(review).get('response',{}).get('content',[]) if x.get('type')=='text').lower()
   state='NO_GO_REVIEW' if re.search(r'\b(blocked|no-go|rejected)\b',review_text) else 'REVIEWED'
  if audit and read(audit[-1]).get('gate')=='FAIL': state='NO_GO_LOGIC'
  tracks_by_task[task]={'task_id':task,'candidate_id':candidate.get('candidate_id','unparsed'),'state':state,'artifact':str(p.relative_to(ROOT)),'review_present':review.exists(),'audit_present':bool(audit)}
 output={'timestamp':datetime.now(timezone.utc).isoformat(),'tracks':sorted(tracks_by_task.values(),key=lambda x:x['task_id']),'validated_strategies':0,'broker_access':False,'demo_orders':False,'live_trading':False}
 target=ROOT/'registry'/'portfolio-state.json';target.write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8');print(json.dumps(output,indent=2))
if __name__=='__main__':main()
