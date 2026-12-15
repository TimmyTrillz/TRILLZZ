#!/usr/bin/env python3
"""Development-only ledger diagnostics; exploratory, never a promotion signal."""
import hashlib,json,math
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def analyze(specs,root=ROOT):
 groups=defaultdict(lambda:{'runs':0,'trades':0,'wins':0,'net_pips':0.0,'assumed_commission_pips':0.0})
 skipped=0
 for spec in specs:
  try:
   path=root/'queue/research-specs'/(spec['candidate_id']+'.json');digest=sha(path)
   dest=root/'evidence/research-candidates'/spec['candidate_id']/digest
   report=json.loads((dest/'report.json').read_text(encoding='utf-8'));proof=json.loads((dest/'independent-replay.json').read_text(encoding='utf-8'));ledger_path=dest/'is-ledger.json'
   stats=report['results']['is'];ledger=json.loads(ledger_path.read_text(encoding='utf-8'))
   if report.get('spec_sha256')!=digest or proof.get('spec_sha256')!=digest or proof.get('decision')!='REPLAY_MATCH' or stats['ledger_sha256']!=sha(ledger_path) or len(ledger)!=stats['trades']:raise ValueError('stale or mismatched evidence')
   commission=float(spec['commission_pips_round_trip']); values=[float(x['net_pips']) for x in ledger]
   if not math.isfinite(commission) or commission<0 or any(not math.isfinite(x) for x in values) or abs(sum(values)-float(stats['net_pips']))>0.11:raise ValueError('invalid ledger totals')
   key=(spec['adapter'],spec['direction'],spec['entry_hour_utc'],spec.get('max_hold_bars',1));item=groups[key]
   item['runs']+=1;item['trades']+=len(values);item['wins']+=sum(v>0 for v in values);item['net_pips']+=sum(values);item['assumed_commission_pips']+=commission*len(values)
  except (OSError,KeyError,ValueError,TypeError,json.JSONDecodeError):skipped+=1
 rows=[]
 for (adapter,direction,hour,hold),v in sorted(groups.items()):
  n=v['trades'];rows.append({'adapter':adapter,'direction':direction,'hour_utc':hour,'max_hold_bars':hold,'runs':v['runs'],'trades':n,'win_rate':round(v['wins']/n,3) if n else None,'net_pips':round(v['net_pips'],2),'net_pips_per_trade':round(v['net_pips']/n,3) if n else None,'assumed_commission_pips':round(v['assumed_commission_pips'],2),'net_plus_assumed_commission_pips':round(v['net_pips']+v['assumed_commission_pips'],2)})
 return {'decision':'DEVELOPMENT_ONLY_RESEARCH_DIAGNOSTICS','groups':rows,'skipped':skipped,'limitations':['Development-year results only; no evaluation-year data is fed back.','Before-commission proxy still includes spread and slippage; it is not gross market return.','Multiple testing, correlated trades and contaminated data make apparent patterns unreliable.','Small groups are diagnostic only and do not establish an edge.']}
def run():
 folder=ROOT/'queue/research-specs';specs=[json.loads(p.read_text(encoding='utf-8')) for p in sorted(folder.glob('STRUCT-FX-*.json'))];result=analyze(specs)
 target=ROOT/'evidence/research-feedback/failure-analysis.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
 return {'decision':result['decision'],'groups':len(result['groups']),'skipped':result['skipped']}
if __name__=='__main__':print(json.dumps(run(),indent=2))
