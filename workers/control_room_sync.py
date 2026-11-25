#!/usr/bin/env python3
"""Publish non-sensitive local control-plane status to the local dashboard."""
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DASH=ROOT.parent/'trillzz-control-room'/'status.json'
def read(p): return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
def main():
 h=read(ROOT/'evidence'/'runtime'/'heartbeat.json'); state=read(ROOT/'evidence'/'runtime'/'autopilot-state.json')
 completed=sorted((p.name for p in (ROOT/'queue'/'completed').glob('*.json')), key=lambda n:(ROOT/'queue'/'completed'/n).stat().st_mtime)
 pending=sorted(p.name for p in (ROOT/'queue'/'pending').glob('*.json') if p.name!='README.md' and read(p).get('status')=='pending')
 register=read(ROOT/'registry'/'strategy-register.json').get('strategies',[])
 portfolio=read(ROOT/'registry'/'portfolio-state.json').get('tracks',[])
 DASH.write_text(json.dumps({'mode':h.get('status','unknown'),'calls_today':state.get('calls',0),'completed_tasks':len(completed),'pending_tasks':pending,'recent_completed':list(reversed(completed[-6:])),'strategies':register,'portfolio_tracks':portfolio,'live_trading':False,'demo_orders':False,'broker_access':False},indent=2)+'\n',encoding='utf-8')
if __name__=='__main__': main()
