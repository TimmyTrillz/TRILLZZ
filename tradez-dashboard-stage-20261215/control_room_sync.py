#!/usr/bin/env python3
"""Publish non-sensitive local control-plane status to the local dashboard."""
from __future__ import annotations
import json
import os
import tempfile
from offline_dashboard import offline_status
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DASH=ROOT.parent/'trillzz-control-room'/'status.json'
def read(p): return json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
def main():
 h=read(ROOT/'evidence'/'runtime'/'heartbeat.json'); state=read(ROOT/'evidence'/'runtime'/'autopilot-state.json'); config=read(ROOT/'config'/'autopilot.json')
 completed=sorted((p.name for p in (ROOT/'queue'/'completed').glob('*.json')), key=lambda n:(ROOT/'queue'/'completed'/n).stat().st_mtime)
 pending=sorted(p.name for p in (ROOT/'queue'/'pending').glob('*.json') if p.name!='README.md' and read(p).get('status')=='pending')
 register=read(ROOT/'registry'/'strategy-register.json').get('strategies',[])
 portfolio=read(ROOT/'registry'/'portfolio-state.json').get('tracks',[])
 hypotheses=read(ROOT/'evidence'/'research-feedback'/'hypothesis-board.json').get('candidates',[])
 for item in hypotheses:
  portfolio.append({'candidate_id':item['candidate_id'],'state':item.get('state','BLOCKED'),'evidence':item.get('evidence','Hypothesis intake and independent review'),'next':item.get('reason','Independent validation required')})
 known={x.get('candidate_id') for x in portfolio}
 for review_path in sorted((ROOT/'evidence'/'research-feedback'/'priority-reviews').glob('*.json')):
  review=read(review_path);cid=review.get('candidate_id')
  if cid and cid not in known:
   portfolio.append({'candidate_id':cid,'state':'NO_GO_REVIEW','evidence':str(review_path.relative_to(ROOT)),'next':'Development replay reviewed; historical engine provenance, independent data, costs and untouched validation remain unresolved.'});known.add(cid)
 failovers=sorted((ROOT/'evidence'/'data-failover').glob('*.json'),key=lambda p:p.stat().st_mtime)
 data=read(failovers[-1]) if failovers else {}
 truefx=sorted((ROOT/'evidence'/'truefx-data-ingest').glob('*.json'),key=lambda p:p.stat().st_mtime)
 truefx_records=[read(p) for p in truefx if p.name!='watch.json']
 ev_queue=read(ROOT/'evidence'/'runtime'/'evtradelabs-queue.json')
 baseline=read(ROOT/'evidence'/'research-baseline'/'report.json')
 catalog=read(ROOT/'evidence'/'runtime'/'evtradelabs-catalog.json').get('files',[])
 targets=sorted((x for x in catalog if x.get('symbol') in {'EURUSD','GBPUSD','AUDUSD','USDJPY'} and x.get('tf')=='M15' and int(x.get('year',9999))<=2025),key=lambda x:(x['symbol'],x['year']))
 done=set(ev_queue.get('done',[])); next_file=next((x.get('key') for x in targets if x.get('key') not in done),None)
 ev_queue['target_total']=len(targets);ev_queue['target_done']=len(done);ev_queue['target_percent']=round((len(done)/len(targets)*100),1) if targets else 0;ev_queue['next_file']=next_file
 payload = {'offline_research':offline_status(ROOT,h),'mode':h.get('status','unknown'),'calls_today':state.get('calls',0),'model_call_limit':config.get('max_model_calls_per_day'),'completed_tasks':len(completed),'pending_tasks':pending,'recent_completed':list(reversed(completed[-6:])),'last_task':read(ROOT/'evidence'/'runtime'/'last-run.json'),'research_baseline':baseline,'strategies':register,'portfolio_tracks':portfolio,'data_status':{'state':data.get('state','NO_DATA_ROUTE'),'price_ready':data.get('validated_price_routes_found',[]),'calendar_ready':data.get('validated_calendar_routes_found',[]),'coverage':data.get('price_coverage',{}),'truefx_imports':truefx_records,'evtradelabs_queue':ev_queue},'live_trading':False,'demo_orders':False,'broker_access':False}
 with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=DASH.parent,delete=False) as f:
  json.dump(payload,f,indent=2)
  f.write('\n')
  tmp=Path(f.name)
 try:
  os.replace(tmp,DASH)
 finally:
  tmp.unlink(missing_ok=True)
if __name__=='__main__': main()
