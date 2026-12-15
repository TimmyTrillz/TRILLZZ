#!/usr/bin/env python3
"""Reprice the original fixed trade ledger; never regenerate entry signals."""
import hashlib,json
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run():
 base=ROOT/'evidence/research-candidates/TRZ-RSI-REV-DEV-001';report=json.loads((base/'report.json').read_text());ledger=base/'development-ledger.json';proof=json.loads((base/'independent-replay.json').read_text())
 if report['ledger_sha256']!=sha(ledger) or proof.get('ledger_sha256')!=sha(ledger) or proof.get('decision')!='REPLAY_MATCH':raise ValueError('replay and ledger must match')
 trades=json.loads(ledger.read_text());net=sum((Decimal(x['net_pips']) for x in trades),Decimal(0));n=len(trades)
 scenarios=[('baseline',Decimal('0'),Decimal('0')),('extra_1_pip_roundtrip_spread',Decimal('1'),Decimal('0')),('double_slippage',Decimal('0'),Decimal('1.6')),('combined',Decimal('1'),Decimal('1.6'))]
 result={'decision':'RESEARCH_ONLY_NO_GO','candidate_id':report['candidate_id'],'ledger_sha256':sha(ledger),'engine_sha256':sha(Path(__file__)),'trades':n,'scenarios':[{'name':name,'additional_spread_pips_per_trade':str(spread),'additional_slippage_pips_per_trade':str(slip),'net_pips':str(net-(spread+slip)*n)} for name,spread,slip in scenarios],'limitations':['Hypothetical additive costs; broker spreads, slippage and commission remain unverified.','Fixed fills and signals; no change in execution path or liquidity model.']}
 (base/'cost-stress.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
