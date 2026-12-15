#!/usr/bin/env python3
"""Prioritise stale evidence for review without using evaluation-year outcomes."""
import hashlib,json
from collections import Counter
from decimal import Decimal,InvalidOperation
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run():
 source=ROOT/'evidence/research-feedback/candidate-register-audit.json';audit=json.loads(source.read_text());items=[]
 for row in audit['research_reports']:
  if row.get('evidence_status')!='STALE_OR_INCOMPLETE':continue
  report=json.loads((ROOT/row['report']).read_text());development=report.get('results',{}).get('is',{}) if isinstance(report.get('results'),dict) else {}
  value=development.get('net_pips',report.get('net_pips'))
  try:net=Decimal(str(value));net=net if net.is_finite() else None
  except (InvalidOperation,ValueError,TypeError):net=None
  tier='P1_POSITIVE_DEVELOPMENT_REVIEW' if net is not None and net>0 else 'P2_UNKNOWN_DEVELOPMENT_EVIDENCE' if net is None else 'P3_NONPOSITIVE_DEVELOPMENT_REVIEW'
  items.append({'candidate_id':row.get('candidate_id'),'report':row['report'],'priority':tier,'development_net_pips':str(net) if net is not None else None,'issues':row['issues'],'decision':'NO_GO','reason':'Priority controls review order only; does not establish profitability or promotion.'})
 for row in audit.get('specs_without_report',[]):items.append({'candidate_id':row['candidate_id'],'priority':'P2_UNKNOWN_DEVELOPMENT_EVIDENCE','decision':'NO_GO','issues':[row['reason']],'report':None})
 result={'decision':'REVIEW_PRIORITY_ONLY_NO_PROMOTION','register_audit_sha256':sha(source),'counts':dict(Counter(x['priority'] for x in items)),'items':sorted(items,key=lambda x:(x['priority'],x.get('candidate_id') or '')),'limitations':['Priority is based on existing development evidence, not untouched performance.','No 2021 evaluation-year metrics are used to set priorities.','Unknown, stale and negative records retain NO_GO.']}
 target=ROOT/'evidence/research-feedback/candidate-audit-priority.json';target.write_text(json.dumps(result,indent=2)+'\n');return {'decision':result['decision'],'counts':result['counts']}
if __name__=='__main__':print(json.dumps(run(),indent=2))
