#!/usr/bin/env python3
"""Hypothetical additive cost stress on independently replayed 2016 trades."""
import hashlib,json
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run():
 base=ROOT/'evidence/research-candidates/TRZ-JPY-INSIDE-FADE-2016-DEV-001';report=json.loads((base/'report.json').read_text());proof=json.loads((base/'independent-replay.json').read_text());ledger=base/'development-ledger.json'
 if report['ledger_sha256']!=sha(ledger) or proof.get('report_sha256')!=sha(base/'report.json') or proof.get('ledger_sha256')!=sha(ledger) or proof.get('decision')!='REPLAY_MATCH':raise ValueError('current replay required')
 trades=json.loads(ledger.read_text());n=len(trades);net=sum((Decimal(x['net_pips']) for x in trades),Decimal(0));cases=[('baseline',Decimal(0)),('extra_1_pip_spread',Decimal(1)),('double_slippage',Decimal('1.6')),('combined',Decimal('2.6'))]
 result={'candidate_id':report['candidate_id'],'decision':'NO_GO','ledger_sha256':sha(ledger),'engine_sha256':sha(Path(__file__)),'trades':n,'scenarios':[{'name':name,'additional_pips_per_trade':str(extra),'net_pips':str(net-extra*n)} for name,extra in cases],'limitations':['Costs are hypothetical, not verified broker costs.','USDJPY pips are not USD account P&L without position size and currency conversion.']}
 (base/'cost-stress.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
