#!/usr/bin/env python3
"""Candidate-specific validation evidence; fail closed on unknowns."""
import csv, hashlib, json
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def evaluate(spec_path, out):
    spec=json.loads(spec_path.read_text(encoding='utf-8'))
    report=json.loads((out/'report.json').read_text(encoding='utf-8'))
    replay=json.loads((out/'independent-replay.json').read_text(encoding='utf-8'))
    checks=[]
    def add(name,status,detail): checks.append({'gate':name,'status':status,'detail':detail})
    locked=digest(spec_path)==report.get('spec_sha256')==replay.get('spec_sha256')
    add('specification_integrity','PASS' if locked else 'FAIL','Current specification must match both recorded hashes.')
    engine_hash=report.get('engine_sha256'); replay_hash=replay.get('replay_engine_sha256')
    code_ok=bool(engine_hash and replay_hash and engine_hash==digest(ROOT/'workers'/'research_engine.py') and replay_hash==digest(ROOT/'workers'/'independent_replay.py'))
    add('code_provenance','PASS' if code_ok else 'BLOCKED','Engine and replay hashes must be recorded and match the current code; older or stale reports require a fresh versioned run.')
    add('preregistration','BLOCKED','Independent timestamp before strategy selection and examination of evaluation data is not established.')
    for split in ('is','oos'):
        year=spec[split+'_year']; path=ROOT/'data'/'evtradelabs'/'canonical'/f"{spec['pair']}_{year}_M15.csv"
        proof=ROOT/'evidence'/'ev-canonical'/f"{spec['pair']}_{year}.json"
        try:
            meta=json.loads(proof.read_text(encoding='utf-8')); actual=digest(path)
            hash_ok=actual==meta['canonical_sha256']==report['data_sha256'][split]
            with path.open(newline='',encoding='utf-8') as f:
                times=[datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00')) for row in csv.DictReader(f)]
            gaps=sum(1 for a,b in zip(times,times[1:]) if (b-a).total_seconds()>900 and a.weekday()==b.weekday() and a.date()==b.date())
            add(f'{split}_source_hash','PASS' if hash_ok else 'FAIL',f'Year {year}; {len(times)} bars; {gaps} same-day gaps longer than 15 minutes.')
            add(f'{split}_coverage','BLOCKED',f'{gaps} same-day gaps require source-session and holiday reconciliation; start/end alone cannot prove completeness.')
        except (OSError,KeyError,ValueError) as exc: add(f'{split}_coverage','BLOCKED',f'Missing or invalid source evidence: {exc}')
    add('replay','PASS' if replay.get('decision')=='REPLAY_MATCH' and locked else 'FAIL','Separate implementation on same machine and data; not an external audit.')
    add('tick_execution','BLOCKED','A partial cross-source tick probe is not a complete candidate-specific independent tick replay with broker-calibrated execution and coverage.')
    add('shared_account_stress','BLOCKED','Research stress tooling exists, but no complete, broker-calibrated concurrent candidate portfolio with verified account rules has passed.')
    for split in ('is','oos'):
        stats=report['results'][split]
        add(f'{split}_expectancy','PASS' if (stats.get('expectancy_pips') or 0)>0 else 'FAIL',f"{stats.get('trades')} trades, {stats.get('expectancy_pips')} net pips per trade under assumed costs.")
        add(f'{split}_sample_size','BLOCKED','No pre-registered statistically justified minimum sample size has been supplied.')
    add('calendar','BLOCKED','Historical event completeness and point-in-time availability are unverified; candidate has no validated news policy.')
    add('broker_costs_and_sizing','BLOCKED','Spread, slippage, commission, financing and broker sizing have not been independently calibrated for the intended account.')
    add('funded_rules_and_shared_account','BLOCKED','Exact purchased account rules, account-level drawdown and concurrent strategy behaviour are not verified.')
    add('out_of_sample_robustness','BLOCKED','One repeatedly reused OOS year is exploratory; untouched holdout and multiple-testing adjustment are required.')
    result={'candidate_id':spec['candidate_id'],'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'NO_GO','checks':checks,'live_trading':False,'reason':'At least one gate is failed or unverified; research results are not deployment evidence.'}
    (out/'validation-gates.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result
