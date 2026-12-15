#!/usr/bin/env python3
"""Prepare MT5 research work only after replay and evidence gates pass.

This program never logs into a broker, places an order, or enables live EA trading.
"""
from __future__ import annotations
import argparse,json,os,subprocess
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
METAEDITOR=Path(os.environ.get('TRILLZZ_METAEDITOR_PATH',r'C:\Program Files\MetaTrader 5\MetaEditor64.exe'))
def read(path:Path)->dict:return json.loads(path.read_text(encoding='utf-8'))
def main()->int:
 p=argparse.ArgumentParser();p.add_argument('task',type=Path);p.add_argument('--compile',action='store_true');a=p.parse_args();task=read(a.task)
 replay=Path(task.get('replay_evidence',''));gate=Path(task.get('evidence_gate',''));spec=Path(task.get('frozen_spec',''));issues=[]
 for label,path in [('replay_evidence',replay),('evidence_gate',gate),('frozen_spec',spec)]:
  if not path.exists():issues.append(f'missing {label}')
 if not issues:
  if read(replay).get('decision')!='REPLAY_MATCH':issues.append('independent replay did not match')
  if read(gate).get('verdict')!='CANDIDATE_READY_FOR_DEMO_REVIEW':issues.append('evidence gate is not candidate-ready')
 if not task.get('mt5_algorithm'):issues.append('missing reviewed mt5_algorithm; refusing to generate placeholder EA')
 record={'timestamp':datetime.now(timezone.utc).isoformat(),'task_id':task.get('task_id'),'candidate_id':task.get('candidate_id'),'mode':'research_only','metaeditor_found':METAEDITOR.exists(),'broker_access':False,'demo_orders':False,'live_trading':False}
 if issues:
  record.update(decision='BLOCKED',reason='; '.join(issues))
 elif a.compile:
  record.update(decision='BLOCKED',reason='Compile remains disabled: require a separately approved compile task and a non-placeholder EA source.')
 else:
  record.update(decision='READY_FOR_VERSIONED_EA_GENERATION',reason='Evidence gates passed. Source generation remains research-only and needs explicit reviewed algorithm.')
 out=ROOT/'evidence'/'mt5-adapter'/f"{task.get('task_id','unknown')}.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8');print(json.dumps(record,indent=2));return 0 if record['decision'].startswith('READY') else 1
if __name__=='__main__':raise SystemExit(main())
