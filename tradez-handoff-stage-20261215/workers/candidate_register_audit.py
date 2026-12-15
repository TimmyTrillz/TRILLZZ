#!/usr/bin/env python3
"""Read-only currentness audit for registered and recorded candidates; no promotion."""
import hashlib,json
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ENGINES={'TRZ-RSI-REV-DEV-001':('rsi_research.py','rsi_independent_replay.py'),'HYP-FX-0001-FORMAL-V1':('hyp_bollinger_research.py','hyp_bollinger_replay.py'),'TRZ-CLOSE-CHANNEL-DEV-001':('channel_dev_research.py','channel_dev_independent.py'),'TRZ-FAILED-BREAK-DEV-001':('failed_break_dev.py','failed_break_independent.py'),'TRZ-EUR-MA-CROSS-DEV-001':('eur_ma_dev.py','eur_ma_independent.py'),'TRZ-GBP-PULLBACK-DEV-001':('gbp_pullback_dev.py','gbp_pullback_independent.py'),'TRZ-JPY-INSIDE-FADE-DEV-001':('jpy_inside_dev.py','jpy_inside_independent.py'),'TRZ-JPY-INSIDE-FADE-2016-DEV-001':('jpy_transfer_dev.py','jpy_transfer_independent.py'),'TRZ-JPY-SESSION-FADE-MULTI-DEV-001':('session_fade_multiyear.py','session_fade_independent.py')}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run():
 specs={}
 for directory in (ROOT/'queue/research-specs',ROOT/'config'):
  for p in directory.glob('*.json'):
   try:
    spec=json.loads(p.read_text(encoding='utf-8'))
    if spec.get('candidate_id'):specs[(spec['candidate_id'],sha(p))]=(p,spec)
   except (OSError,ValueError,TypeError):pass
 entries=[];seen=set()
 for p in sorted((ROOT/'evidence/research-candidates').rglob('report.json')):
  try:
   report=json.loads(p.read_text(encoding='utf-8'));cid=report['candidate_id'];seen.add(cid);issues=[];pair=specs.get((cid,report.get('spec_sha256')))
   if not pair:issues.append('current specification missing or hash mismatch')
   symbol=pair[1].get('symbol',pair[1].get('pair')) if pair else None
   names=ENGINES.get(cid,('research_engine.py','independent_replay.py') if cid.startswith('STRUCT-FX-') or (pair and pair[1].get('adapter')) else (None,None))
   if not names[0] or report.get('engine_sha256')!=sha(ROOT/'workers'/names[0]):issues.append('research engine hash missing, unknown, or stale')
   if report.get('parent_engine_sha256') and report['parent_engine_sha256']!=sha(ROOT/'workers/jpy_inside_dev.py'):issues.append('parent engine stale')
   if report.get('parent_spec_sha256') and report['parent_spec_sha256']!=sha(ROOT/'config/usdjpy_inside_fade_dev_v1.json'):issues.append('parent specification stale')
   data=report.get('data_sha256')
   if isinstance(data,dict) and pair:
    for split,digest in data.items():
     year=int(split) if str(split).isdigit() else pair[1].get(split+'_year');path=ROOT/'data/evtradelabs/canonical'/f'{symbol}_{year}_M15.csv'
     if not path.exists() or sha(path)!=digest:issues.append(split+' data missing or stale')
   elif isinstance(data,str) and pair:
    year=pair[1].get('development_year');path=ROOT/'data/evtradelabs/canonical'/f'{symbol}_{year}_M15.csv'
    if not path.exists() or sha(path)!=data:issues.append('development data missing or stale')
   else:issues.append('data hashes unavailable')
   proofpath=p.parent/'independent-replay.json';proof=json.loads(proofpath.read_text(encoding='utf-8')) if proofpath.exists() else {}
   if proof.get('decision')!='REPLAY_MATCH' or proof.get('spec_sha256')!=report.get('spec_sha256'):issues.append('independent replay missing or mismatch')
   if names[1] and proof.get('replay_engine_sha256')!=sha(ROOT/'workers'/names[1]):issues.append('replay engine hash missing or stale')
   if proof.get('independent_engine_sha256') and proof['independent_engine_sha256']!=sha(ROOT/'workers/jpy_inside_independent.py'):issues.append('independent replay dependency stale')
   if proof.get('report_sha256') and proof['report_sha256']!=sha(p):issues.append('replay report hash stale')
   for split in ('is','oos'):
    if split in report.get('results',{}):
     path=p.parent/(split+'-ledger.json')
     if not path.exists() or sha(path)!=report['results'][split].get('ledger_sha256'):issues.append(split+' ledger missing or stale')
   if report.get('ledger_sha256'):
    path=p.parent/'development-ledger.json'
    if not path.exists() or sha(path)!=report['ledger_sha256']:issues.append('development ledger missing or stale')
   entries.append({'candidate_id':cid,'report':str(p.relative_to(ROOT)),'decision':'NO_GO','evidence_status':'STALE_OR_INCOMPLETE' if issues else 'HASHES_CURRENT_NOT_VALIDATED','issues':issues})
  except (OSError,ValueError,TypeError,KeyError,json.JSONDecodeError) as exc:entries.append({'report':str(p.relative_to(ROOT)),'decision':'NO_GO','evidence_status':'UNREADABLE','issues':[str(exc)]})
 register=json.loads((ROOT/'registry/strategy-register.json').read_text());official=[]
 for x in register.get('strategies',[]):official.append({'candidate_id':x.get('id'),'existing_decision':x.get('decision'),'audit_decision':'NO_GO','reason':'Preserve existing rejection; current strategy-wide promotion evidence not established.'})
 boardpath=ROOT/'evidence/research-feedback/hypothesis-board.json';board=json.loads(boardpath.read_text()) if boardpath.exists() else {};unmatched=[{'candidate_id':x.get('candidate_id'),'decision':'NO_GO','state':x.get('state'),'reason':x.get('reason')} for x in board.get('candidates',[]) if x.get('candidate_id') not in seen]
 specs_without_report=[{'candidate_id':cid,'spec':str(path.relative_to(ROOT)),'spec_sha256':digest,'decision':'NO_GO','reason':'No local research report found for candidate ID.'} for (cid,digest),(path,item) in sorted(specs.items()) if cid not in seen]
 portfolio=json.loads((ROOT/'registry/portfolio-state.json').read_text(encoding='utf-8'))
 routes_without_report=[{'candidate_id':x.get('candidate_id'),'state':x.get('state'),'decision':'NO_GO','reason':'Portfolio route has no local candidate research report.'} for x in portfolio.get('tracks',[]) if x.get('candidate_id') not in seen]
 result={'decision':'REGISTER_AUDIT_NO_PROMOTIONS','registered_strategies':official,'research_reports':entries,'board_without_research_report':unmatched,'specs_without_report':specs_without_report,'portfolio_routes_without_report':routes_without_report,'counts':dict(Counter(x['evidence_status'] for x in entries)),'limitations':['Audits evidence and code hashes; hash currency is not independent profitability, completeness, or account-rule validation.','A report can be current yet still fail data, sample, costs, news or untouched-holdout gates.','External and unregistered conversations cannot be enumerated from local files.']}
 out=ROOT/'evidence/research-feedback/candidate-register-audit.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return {'decision':result['decision'],'registered':len(official),'reports':len(entries),'board_without_report':len(unmatched),'specs_without_report':len(specs_without_report),'routes_without_report':len(routes_without_report),'counts':result['counts']}
if __name__=='__main__':print(json.dumps(run(),indent=2))
