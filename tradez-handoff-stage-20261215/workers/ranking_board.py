#!/usr/bin/env python3
"""Publish only replay-matched candidates to the visual strategy register."""
from __future__ import annotations
import argparse,json
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main()->int:
 p=argparse.ArgumentParser();p.add_argument('package',type=Path);a=p.parse_args();d=json.loads(a.package.read_text(encoding='utf-8'))
 replay=Path(d.get('replay_evidence',''));gate=Path(d.get('evidence_gate',''));register=ROOT/'registry'/'strategy-register.json'
 problems=[]
 if not replay.exists():problems.append('missing replay evidence')
 if not gate.exists():problems.append('missing evidence gate')
 if not problems:
  r=json.loads(replay.read_text(encoding='utf-8'));g=json.loads(gate.read_text(encoding='utf-8'))
  if r.get('decision')!='REPLAY_MATCH':problems.append('independent replay did not match')
  if g.get('verdict')!='CANDIDATE_READY_FOR_DEMO_REVIEW':problems.append('evidence gate not ready')
 output={'timestamp':datetime.now(timezone.utc).isoformat(),'candidate_id':d.get('candidate_id'),'decision':'RANKED_RESEARCH_CANDIDATE' if not problems else 'NO_GO','problems':problems,'live_trading':False,'demo_orders':False,'broker_access':False}
 if not problems:
  board=json.loads(register.read_text(encoding='utf-8')); strategy={'id':d['candidate_id'],'owner':'Independent replay','version':d.get('version','unknown'),'markets':d.get('markets',[]),'timeframe':d.get('timeframe','unknown'),'tested_dates':d.get('tested_dates','unknown'),'sample_size':d.get('sample_size','unknown'),'after_cost_net_pnl':d.get('after_cost_net_pnl','unverified'),'expectancy':d.get('expectancy','unverified'),'drawdown':d.get('drawdown','unverified'),'evidence_quality':'Replay matched; still requires a separate human demo-forward-test decision.','decision':'RESEARCH CANDIDATE — NOT DEPLOYED','next_step':'Human review before any demo-forward test.'}
  if not any(x.get('id')==strategy['id'] for x in board['strategies']):board['strategies'].append(strategy);register.write_text(json.dumps(board,indent=2)+'\n',encoding='utf-8')
 out=ROOT/'evidence'/'ranking'/f"{d.get('candidate_id','unknown')}.json";out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8');print(json.dumps(output,indent=2));return 0 if not problems else 1
if __name__=='__main__':raise SystemExit(main())
