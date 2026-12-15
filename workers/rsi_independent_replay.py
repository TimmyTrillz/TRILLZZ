#!/usr/bin/env python3
"""Independent Decimal implementation for fixed RSI reversal development ledger."""
import csv,hashlib,json
from datetime import datetime,timedelta,timezone
from decimal import Decimal
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def run():
 base=ROOT/'evidence/research-candidates/TRZ-RSI-REV-DEV-001';report=json.loads((base/'report.json').read_text());specpath=ROOT/'config/rsi_reversal_dev_v1.json';spec=json.loads(specpath.read_text());source=ROOT/'data/evtradelabs/canonical/AUDUSD_2020_M15.csv'
 if sha(specpath)!=report['spec_sha256'] or sha(source)!=report['data_sha256'] or sha(base/'development-ledger.json')!=report['ledger_sha256']:raise ValueError('input or ledger hash mismatch')
 if spec['family']!='simple_rsi_extreme_reversal_v1' or spec['development_year']!=2020 or spec['rsi_period']!=14 or spec['holding_bars']!=1:raise ValueError('unsupported replay rules')
 with source.open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
 expected=json.loads((base/'development-ledger.json').read_text());actual=[]
 for i in range(15,len(rows)-1):
  times=[datetime.fromisoformat(row['timestamp_utc'].replace('Z','+00:00')) for row in rows[i-15:i+2]];t=times[-2]
  if any(x.utcoffset()!=timedelta(0) for x in times) or t.year!=2020 or t.weekday()>=5 or t.hour!=8 or t.minute!=0:continue
  if any((times[k+1]-times[k]).total_seconds()!=900 for k in range(16)):continue
  changes=[Decimal(rows[j+1]['bid_close'])-Decimal(rows[j]['bid_close']) for j in range(i-15,i-1)]
  ups=sum((x for x in changes if x>0),Decimal(0));downs=-sum((x for x in changes if x<0),Decimal(0));strength=Decimal(50) if ups+downs==0 else 100*ups/(ups+downs)
  if 30<=strength<=70:continue
  side='long' if strength<30 else 'short';pip=Decimal(str(spec['pip_size']));slip=Decimal(str(spec['slippage_pips_each_fill']))*pip
  opened=Decimal(rows[i]['ask_open' if side=='long' else 'bid_open'])+(slip if side=='long' else -slip)
  closed=Decimal(rows[i+1]['bid_open' if side=='long' else 'ask_open'])+(-slip if side=='long' else slip)
  pnl=(closed-opened)/pip*(1 if side=='long' else -1)-Decimal(str(spec['commission_pips_round_trip']))
  actual.append({'entry_utc':rows[i]['timestamp_utc'],'exit_utc':rows[i+1]['timestamp_utc'],'side':side,'entry':str(opened),'exit':str(closed),'net_pips':str(pnl)})
 decision='REPLAY_MATCH' if actual==expected else 'REPLAY_MISMATCH'
 result={'decision':decision,'trades':len(actual),'expected_trades':len(expected),'spec_sha256':sha(specpath),'data_sha256':sha(source),'ledger_sha256':sha(base/'development-ledger.json'),'replay_engine_sha256':sha(Path(__file__)),'limitations':['Independent implementation on the same 2020 data and machine; not a profitability claim.','Random controls are not independently replayed by this check.']}
 (base/'independent-replay.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return result
if __name__=='__main__':print(json.dumps(run(),indent=2))
