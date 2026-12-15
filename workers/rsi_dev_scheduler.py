#!/usr/bin/env python3
"""Re-run fixed development candidate only when source or code hashes change."""
import json
from pathlib import Path
import rsi_research,rsi_independent_replay
ROOT=Path(__file__).resolve().parents[1]
def run():
 base=ROOT/'evidence/research-candidates/TRZ-RSI-REV-DEV-001';report=base/'report.json';replay=base/'independent-replay.json';spec=ROOT/'config/rsi_reversal_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv'
 try:
  expected={'spec_sha256':rsi_research.sha(spec),'data_sha256':rsi_research.sha(data),'engine_sha256':rsi_research.sha(ROOT/'workers/rsi_research.py')}
  current=json.loads(report.read_text(encoding='utf-8')) if report.exists() else {}
  if not all(current.get(k)==v for k,v in expected.items()) or current.get('ledger_sha256')!=rsi_research.sha(base/'development-ledger.json'):current=rsi_research.run()
  proof=json.loads(replay.read_text(encoding='utf-8')) if replay.exists() else {}
  required={'spec_sha256':expected['spec_sha256'],'data_sha256':expected['data_sha256'],'ledger_sha256':current['ledger_sha256'],'replay_engine_sha256':rsi_research.sha(ROOT/'workers/rsi_independent_replay.py')}
  if not all(proof.get(k)==v for k,v in required.items()):proof=rsi_independent_replay.run()
  return {'candidate_id':current['candidate_id'],'decision':'NO_GO','trades':current['trades'],'net_pips':current['net_pips'],'replay':proof['decision'],'controls_at_least_as_good':current['controls_at_least_as_good'],'controls':len(current['control_totals_pips'])}
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:return {'candidate_id':'TRZ-RSI-REV-DEV-001','decision':'NO_GO','state':'BLOCKED','reason':str(exc)}
if __name__=='__main__':print(json.dumps(run(),indent=2))
