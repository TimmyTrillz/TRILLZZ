#!/usr/bin/env python3
"""Development-only cost decomposition and trade-frequency diagnostic."""
import csv,hashlib,json
from collections import Counter
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run():
 base=ROOT/'evidence/research-candidates/TRZ-JPY-INSIDE-FADE-DEV-001';report=json.loads((base/'report.json').read_text());proof=json.loads((base/'independent-replay.json').read_text());ledgerfile=base/'development-ledger.json';data=ROOT/'data/evtradelabs/canonical/USDJPY_2017_M15.csv'
 if sha(ledgerfile)!=report['ledger_sha256'] or sha(data)!=report['data_sha256'] or proof.get('report_sha256')!=sha(base/'report.json') or proof.get('decision')!='REPLAY_MATCH':raise ValueError('current replayed ledger and source required')
 with data.open(newline='',encoding='utf-8') as f:bars={row['timestamp_utc']:row for row in csv.DictReader(f)}
 trades=json.loads(ledgerfile.read_text());net=sum((Decimal(x['net_pips']) for x in trades),Decimal(0));spread=Decimal(0);gross=Decimal(0);peak=Decimal(0);equity=Decimal(0);dd=Decimal(0)
 for x in trades:
  entry=bars[x['entry_utc']];exit=bars[x['exit_utc']];eb=Decimal(entry['bid_open']);ea=Decimal(entry['ask_open']);xb=Decimal(exit['bid_open']);xa=Decimal(exit['ask_open']);spread+=((ea-eb)+(xa-xb))/(Decimal('0.01')*2);gross+=(((xb+xa)/2-(eb+ea)/2)/Decimal('0.01'))*(1 if x['side']=='long' else -1);equity+=Decimal(x['net_pips']);peak=max(peak,equity);dd=max(dd,peak-equity)
 n=len(trades);modeled=spread+Decimal('2.8')*n
 if abs(gross-modeled-net)>Decimal('0.000001'):raise ValueError('cost decomposition does not reconcile')
 result={'decision':'DEVELOPMENT_DIAGNOSTIC_NOT_VALIDATION','data_sha256':sha(data),'ledger_sha256':sha(ledgerfile),'engine_sha256':sha(Path(__file__)),'period':'2017 only','trades':n,'eligible_sessions':report['eligible_sessions'],'trades_per_eligible_session':str(Decimal(n)/report['eligible_sessions']) if report['eligible_sessions'] else None,'net_pips':str(net),'net_pips_per_trade':str(net/n) if n else None,'additional_pips_per_trade_to_break_even':str(net/n) if n else None,'midprice_move_pips_before_costs':str(gross),'modeled_spread_pips':str(spread),'assumed_slippage_pips':str(Decimal('1.6')*n),'assumed_commission_pips':str(Decimal('1.2')*n),'max_drawdown_pips':str(dd),'trades_by_month':dict(sorted(Counter(x['entry_utc'][:7] for x in trades).items())),'limitations':['Results use indicative M15 bid/ask bar opens, not tick fills.','Commission, slippage, and time exit are assumptions; no protective stop or broker account validation.','Only 15 development trades; the same period informed selection and is not an untouched holdout.','Pips in USDJPY do not directly translate into account USD without position size and currency conversion.']}
 (base/'economics-diagnostic.json').write_text(json.dumps(result,indent=2)+'\n');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
