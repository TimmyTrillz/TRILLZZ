#!/usr/bin/env python3
"""Independently replay unchanged rules and 2016 matched controls."""
import csv,hashlib,json
from decimal import Decimal
from pathlib import Path
import jpy_inside_independent
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run():
 base=ROOT/'evidence/research-candidates/TRZ-JPY-INSIDE-FADE-2016-DEV-001';report=json.loads((base/'report.json').read_text());spec=ROOT/'config/usdjpy_inside_fade_2016_transfer_v1.json';parent=ROOT/'config/usdjpy_inside_fade_dev_v1.json';data=ROOT/'data/evtradelabs/canonical/USDJPY_2016_M15.csv';ledger=base/'development-ledger.json'
 for key,path in [('spec_sha256',spec),('parent_spec_sha256',parent),('data_sha256',data),('ledger_sha256',ledger),('parent_engine_sha256',ROOT/'workers/jpy_inside_dev.py')]:
  if report[key]!=sha(path):raise ValueError('stale '+key)
 with data.open(newline='',encoding='utf-8') as f:rows=list(csv.DictReader(f))
 actual,controls=jpy_inside_independent.simulate(rows,2016,42914);tradematch=actual==json.loads(ledger.read_text());controlmatch=len(controls)==len(report['control_totals_pips']) and all(Decimal(a)==Decimal(b) for a,b in zip(controls,report['control_totals_pips']))
 result={'decision':'REPLAY_MATCH' if tradematch and controlmatch else 'REPLAY_MISMATCH','trade_match':tradematch,'controls_match':controlmatch,'trades':len(actual),'controls':len(controls),'spec_sha256':sha(spec),'data_sha256':sha(data),'ledger_sha256':sha(ledger),'report_sha256':sha(base/'report.json'),'replay_engine_sha256':sha(Path(__file__)),'independent_engine_sha256':sha(ROOT/'workers/jpy_inside_independent.py'),'limitations':['Separate implementation but same source and pseudorandom generator.','Year selected after earlier result; exploratory only.']}
 (base/'independent-replay.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
