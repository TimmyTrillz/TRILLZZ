#!/usr/bin/env python3
"""Re-run highest-priority stale development ledger without changing old evidence."""
import csv,hashlib,json
from decimal import Decimal
from pathlib import Path
import research_engine
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def development_proof_hash(proof):
 stable={'decision':proof.get('decision'),'spec_sha256':proof.get('spec_sha256'),'replay_engine_sha256':proof.get('replay_engine_sha256'),'is':proof.get('results',{}).get('is')}
 return hashlib.sha256(json.dumps(stable,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def run():
 priority=ROOT/'evidence/research-feedback/candidate-audit-priority.json';items=json.loads(priority.read_text())['items'];results=[]
 for item in items:
  if item['priority']!='P1_POSITIVE_DEVELOPMENT_REVIEW':continue
  try:
   cid=item['candidate_id'];spec=ROOT/'queue/research-specs'/(cid+'.json');definition=json.loads(spec.read_text());oldreport=ROOT/item['report'];report=json.loads(oldreport.read_text());data=ROOT/'data/evtradelabs/canonical'/f"{definition['pair']}_{definition['is_year']}_M15.csv";provenance=json.loads((ROOT/'evidence/ev-canonical'/f"{definition['pair']}_{definition['is_year']}.json").read_text());ledger=oldreport.parent/'is-ledger.json';proof=oldreport.parent/'independent-replay.json';oldproof=json.loads(proof.read_text());out=ROOT/'evidence/research-feedback/priority-reviews'/(cid+'.json')
   proof_hash=development_proof_hash(oldproof)
   expected={'spec_sha256':sha(spec),'development_data_sha256':sha(data),'old_ledger_sha256':sha(ledger),'current_engine_sha256':sha(ROOT/'workers/research_engine.py'),'development_independent_proof_sha256':proof_hash,'review_engine_sha256':sha(Path(__file__))}
   if report['spec_sha256']!=expected['spec_sha256'] or report['data_sha256']['is']!=expected['development_data_sha256'] or provenance['canonical_sha256']!=expected['development_data_sha256'] or report['results']['is']['ledger_sha256']!=expected['old_ledger_sha256']:raise ValueError('development provenance mismatch')
   old=json.loads(out.read_text()) if out.exists() else {}
   if all(old.get(k)==v for k,v in expected.items()):results.append({'candidate_id':cid,'decision':old['decision'],'state':old['state']});continue
   with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
   current=research_engine.simulate(rows,definition);prior=json.loads(ledger.read_text());same=len(current)==len(prior) and all(a.keys()==b.keys() and all((abs(Decimal(str(a[k]))-Decimal(str(b[k])))<=Decimal('0.0000001') if k in ('entry','exit','net_pips') else a[k]==b[k]) for k in a) for a,b in zip(current,prior))
   independent=oldproof.get('decision')=='REPLAY_MATCH' and oldproof.get('spec_sha256')==expected['spec_sha256'] and oldproof.get('replay_engine_sha256')==sha(ROOT/'workers/independent_replay.py') and oldproof.get('results',{}).get('is',{}).get('decision')=='MATCH'
   net=sum((Decimal(str(x['net_pips'])) for x in current),Decimal(0));result={'candidate_id':cid,'decision':'NO_GO','state':'DEVELOPMENT_LEDGER_REPRODUCED' if same and independent else 'BLOCKED_LEDGER_OR_REPLAY_MISMATCH',**expected,'trades':len(current),'development_net_pips':str(net),'prior_ledger_matches_current_engine':same,'development_independent_replay_current':independent,'limitations':['Reuses development data and prior independent proof; not independent market data or untouched validation.','Existing report remains immutable; its missing original engine hash is not retroactively proven.','Does not select or tune on the 2021 evaluation period.','Broker costs, news, sample size and funded rules remain unverified.']};out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n');results.append({'candidate_id':cid,'decision':'NO_GO','state':result['state'],'trades':len(current),'development_net_pips':str(net)})
  except (OSError,ValueError,TypeError,KeyError,json.JSONDecodeError) as exc:results.append({'candidate_id':item.get('candidate_id'),'decision':'NO_GO','state':'BLOCKED','reason':str(exc)})
 return {'decision':'REVIEW_ONLY_NO_PROMOTIONS','results':results}
if __name__=='__main__':print(json.dumps(run(),indent=2))
