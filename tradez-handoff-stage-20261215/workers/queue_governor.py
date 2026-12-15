#!/usr/bin/env python3
"""Classify legacy queue entries without deleting or silently running them."""
from __future__ import annotations
import json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];PENDING=ROOT/'queue'/'pending';COMPLETED=ROOT/'queue'/'completed'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def main():
 completed={read(p).get('task_id') for p in COMPLETED.glob('*.json')}; rows=[]
 for p in sorted(PENDING.glob('*.json')):
  if p.name=='README.md':continue
  task=read(p); tid=task.get('task_id');status=task.get('status','pending')
  if status=='superseded':classification='superseded_preserved'
  elif tid in completed:classification='duplicate_completed_preserved'
  elif task.get('lifecycle'):classification='managed_lifecycle'
  elif task.get('autorun') is True:classification='legacy_autorun_requires_adoption'
  else:classification='legacy_manual_backlog'
  rows.append({'file':p.name,'task_id':tid,'classification':classification,'autorun':bool(task.get('autorun')),'worker':task.get('worker')})
 out={'timestamp':datetime.now(timezone.utc).isoformat(),'policy':'Legacy tasks are never deleted or auto-run until explicitly adopted; duplicate and superseded records stay preserved.','entries':rows}
 target=ROOT/'registry'/'queue-catalog.json';target.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
