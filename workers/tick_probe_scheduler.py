#!/usr/bin/env python3
"""Run the explicitly scoped HistData probe when its inputs or engine change."""
import json
from pathlib import Path
import histdata_tick_probe as probe
import independent_tick_replay
import netting_histdata_probe
ROOT=Path(__file__).resolve().parents[1]
def run():
 spec=ROOT/'queue/research-specs/TRZ-HOLD4-001.json';archive=ROOT/'data/histdata/inbox/HISTDATA_COM_ASCII_AUDUSD_T_202012.zip'
 target=ROOT/'evidence/tick-replay/TRZ-HOLD4-001/histdata-dec2020-probe.json'
 try:
  spec_hash=probe.sha(spec);ledger=ROOT/'evidence/research-candidates/TRZ-HOLD4-001'/spec_hash/'is-ledger.json'
  expected={'spec_sha256':spec_hash,'tick_archive_sha256':probe.sha(archive),'bar_ledger_sha256':probe.sha(ledger),'tick_engine_sha256':probe.sha(ROOT/'workers/tick_execution.py'),'probe_sha256':probe.sha(ROOT/'workers/histdata_tick_probe.py')}
  current=False
  if target.exists():
   old=json.loads(target.read_text(encoding='utf-8'))
   current=all(old.get(k)==v for k,v in expected.items())
  if not current:probe.run()
  independent=target.parent/'independent-tick-replay.json';current_replay=False
  if independent.exists():
   previous=json.loads(independent.read_text(encoding='utf-8'))
   current_replay=previous.get('source_probe_sha256')==probe.sha(target) and previous.get('independent_engine_sha256')==probe.sha(ROOT/'workers/independent_tick_replay.py')
  if not current_replay:independent_tick_replay.run()
  result=json.loads(independent.read_text(encoding='utf-8'))
  if result['decision']!='REPLAY_MATCH':
   return {'decision':'BLOCKED','reason':'independent tick replay did not match'}
  account_target=ROOT/'evidence/account-risk/histdata-dec2020-netting-probe.json'
  account_expected={'source_tick_probe_sha256':probe.sha(target),'independent_tick_replay_sha256':probe.sha(independent),'tick_archive_sha256':probe.sha(archive),'engines_sha256':netting_histdata_probe.engine_hashes()}
  account_current=False
  if account_target.exists():
   previous=json.loads(account_target.read_text(encoding='utf-8'))
   account_current=all(previous.get(k)==v for k,v in account_expected.items())
  if not account_current:netting_histdata_probe.run()
  account=json.loads(account_target.read_text(encoding='utf-8'))
  return {'decision':'CURRENT_RESEARCH_ONLY','windows':len(result['windows']),'independent_tick_replay':result['decision'],'account_probe':account['decision'],'account_blocked_windows':sum(x['decision']=='BLOCKED' for x in account['results'])}
 except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:return {'decision':'BLOCKED','reason':str(exc)}
