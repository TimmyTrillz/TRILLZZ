#!/usr/bin/env python3
"""Fixed-rule, research-only M15 baseline. No brokerage or promotion."""
import csv, hashlib, json
from datetime import datetime, timezone, timedelta
from decimal import Decimal
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SPEC=ROOT/'config'/'research_baseline_v1.json'

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def simulate(rows, spec):
    trades=[]; pip=spec['pip_size']; slip=spec['slippage_pips_each_fill']*pip
    holding=spec.get('max_hold_bars',1); stop=spec.get('stop_pips'); target=spec.get('target_pips'); last_exit=None
    if type(holding) is not int or not 1<=holding<=16: raise ValueError('invalid holding period')
    if any(v is not None and (not isinstance(v,(int,float)) or isinstance(v,bool) or not 0<v<=500) for v in (stop,target)): raise ValueError('invalid exit threshold')
    for i in range(1,len(rows)-2):
        a,b,c=rows[i-1:i+2]
        t=datetime.fromisoformat(b['timestamp_utc'].replace('Z','+00:00'))
        if t.weekday()>=5 or t.hour!=spec.get('entry_hour_utc',8) or t.minute!=0: continue
        if holding>1 and (t+timedelta(minutes=15*holding)).date()!=t.date(): continue
        if last_exit is not None and t<last_exit: continue
        tprev=datetime.fromisoformat(a['timestamp_utc'].replace('Z','+00:00'))
        tnext=datetime.fromisoformat(c['timestamp_utc'].replace('Z','+00:00'))
        if (t-tprev).total_seconds()!=900 or (holding==1 and 'max_hold_bars' not in spec and (tnext-t).total_seconds()!=900): continue
        previous=float(a['bid_close'])-float(a['bid_open'])
        if spec.get('adapter')=='wick_rejection_v1':
            op=Decimal(a['bid_open']); close=Decimal(a['bid_close']); high=Decimal(a['bid_high']); low=Decimal(a['bid_low']); span=high-low
            previous=1 if span>0 and (min(op,close)-low)*10>span*6 else -1 if span>0 and (high-max(op,close))*10>span*6 else 0
        if spec.get('adapter')=='two_bar_acceleration_v1':
            if i<2: continue
            older=rows[i-2]; oldtime=datetime.fromisoformat(older['timestamp_utc'].replace('Z','+00:00'))
            if (tprev-oldtime).total_seconds()!=900: continue
            first=Decimal(str(older['bid_close']))-Decimal(str(older['bid_open']))
            second=Decimal(str(a['bid_close']))-Decimal(str(a['bid_open']))
            previous=1 if first>0 and second>first else -1 if first<0 and second<first else 0
        if spec.get('adapter')=='previous_day_break_v1':
            day=(t-timedelta(days=1)).date(); history=[r for r in rows[max(0,i-192):i] if datetime.fromisoformat(r['timestamp_utc'].replace('Z','+00:00')).date()==day]
            if len(history)<80: continue
            high=max(float(r['bid_high']) for r in history);low=min(float(r['bid_low']) for r in history);close=float(a['bid_close'])
            previous=1 if close>high else -1 if close<low else 0
        if spec.get('adapter')=='range_contraction_v1':
            if i<2: continue
            older=rows[i-2]; oldtime=datetime.fromisoformat(older['timestamp_utc'].replace('Z','+00:00'))
            if (tprev-oldtime).total_seconds()!=900: continue
            oldrange=float(older['bid_high'])-float(older['bid_low']); newrange=float(a['bid_high'])-float(a['bid_low'])
            if oldrange<=0 or newrange>oldrange*0.5: previous=0
        if spec.get('adapter') in ('two_bar_reversal_v1','inside_bar_break_v1','engulfing_close_v1','two_bar_momentum_v1'):
            if i<2: continue
            older=rows[i-2]; oldtime=datetime.fromisoformat(older['timestamp_utc'].replace('Z','+00:00'))
            if (tprev-oldtime).total_seconds()!=900: continue
            old=float(older['bid_close'])-float(older['bid_open'])
            if spec['adapter']=='two_bar_reversal_v1': previous=1 if old<0 and previous>0 else -1 if old>0 and previous<0 else 0
            elif spec['adapter']=='two_bar_momentum_v1': previous=1 if old>0 and previous>0 else -1 if old<0 and previous<0 else 0
            elif spec['adapter']=='engulfing_close_v1': previous=1 if old<0 and previous>0 and float(a['bid_close'])>float(older['bid_high']) else -1 if old>0 and previous<0 and float(a['bid_close'])<float(older['bid_low']) else 0
            else:
                if i<3: continue
                mother,inside,trigger=rows[i-3:i]
                dates=[datetime.fromisoformat(x['timestamp_utc'].replace('Z','+00:00')) for x in (mother,inside,trigger)]
                if any((dates[j+1]-dates[j]).total_seconds()!=900 for j in (0,1)): continue
                contained=float(inside['bid_high'])<float(mother['bid_high']) and float(inside['bid_low'])>float(mother['bid_low'])
                close=float(trigger['bid_close']); previous=(1 if close>float(inside['bid_high']) else -1 if close<float(inside['bid_low']) else 0) if contained else 0
        if spec.get('adapter') in ('four_bar_breakout_v1','four_bar_mean_reversion_v1','four_bar_trend_v1'):
            if i<5: continue
            window=rows[i-5:i]
            if any((datetime.fromisoformat(window[j+1]['timestamp_utc'].replace('Z','+00:00'))-datetime.fromisoformat(window[j]['timestamp_utc'].replace('Z','+00:00'))).total_seconds()!=900 for j in range(4)): continue
            close=float(a['bid_close']); high=max(float(x['bid_high']) for x in window[:4]); low=min(float(x['bid_low']) for x in window[:4])
            if spec['adapter']=='four_bar_breakout_v1': previous=1 if close>high else -1 if close<low else 0
            elif spec['adapter']=='four_bar_mean_reversion_v1':
                mean=sum(float(x['bid_close']) for x in window[:4])/4; previous=1 if close>mean else -1 if close<mean else 0
            else:
                moves=[float(x['bid_close'])-float(x['bid_open']) for x in window[1:]]
                previous=1 if all(x>0 for x in moves) else -1 if all(x<0 for x in moves) else 0
        if not previous: continue
        direction=spec.get('direction','continuation')
        side='long' if (previous>0)==(direction=='continuation') else 'short'
        entry=float(b['ask_open'] if side=='long' else b['bid_open'])+(slip if side=='long' else -slip)
        reason='time_exit';chosen=None
        for step in range(1,holding+1):
            if i+step>=len(rows): raise ValueError('missing exit bar for open position')
            observed=rows[i+step];instant=datetime.fromisoformat(observed['timestamp_utc'].replace('Z','+00:00'))
            if instant!=t+timedelta(minutes=15*step): raise ValueError('missing bar during open position')
            unit=Decimal(str(pip));entry_exact=Decimal(str(b['ask_open'] if side=='long' else b['bid_open']))+(Decimal(str(spec['slippage_pips_each_fill']))*unit*(1 if side=='long' else -1))
            mark=Decimal(str(observed['bid_open'] if side=='long' else observed['ask_open']));move=(mark-entry_exact)/unit*(1 if side=='long' else -1)
            if stop is not None and move<=-Decimal(str(stop)): reason='stop_at_open';chosen=observed;break
            if target is not None and move>=Decimal(str(target)): reason='target_at_open';chosen=observed;break
            if step==holding: chosen=observed
        c=chosen;last_exit=datetime.fromisoformat(c['timestamp_utc'].replace('Z','+00:00'))
        exit_price=float(c['bid_open'] if side=='long' else c['ask_open'])+(-slip if side=='long' else slip)
        pnl=(exit_price-entry)/pip*(1 if side=='long' else -1)-spec['commission_pips_round_trip']
        trade={'entry_utc':b['timestamp_utc'],'exit_utc':c['timestamp_utc'],'side':side,'entry':entry,'exit':exit_price,'net_pips':round(pnl,8)}
        if 'max_hold_bars' in spec or stop is not None or target is not None:trade['exit_reason']=reason
        trades.append(trade)
    return trades

def run(spec_path=SPEC, out=None):
    spec=json.loads(spec_path.read_text()); out=out or ROOT/'evidence'/'research-baseline';out.mkdir(parents=True,exist_ok=True)
    results={}; hashes={}
    for split in ('is','oos'):
        year=spec[split+'_year']; file=ROOT/'data'/'evtradelabs'/'canonical'/f"{spec['pair']}_{year}_M15.csv"; proof=ROOT/'evidence'/'ev-canonical'/f"{spec['pair']}_{year}.json"
        if not file.exists() or not proof.exists(): raise ValueError(f'missing canonical data or provenance: {year}')
        audit=json.loads(proof.read_text()); digest=sha(file)
        if audit.get('canonical_sha256')!=digest: raise ValueError(f'data hash mismatch: {year}')
        with file.open(newline='',encoding='utf-8') as h: rows=list(csv.DictReader(h))
        trades=simulate(rows,spec); replay=simulate(rows,spec)
        if trades!=replay: raise ValueError('deterministic replay mismatch')
        ledger=out/f'{split}-ledger.json'; ledger.write_text(json.dumps(trades,indent=2)+'\n',encoding='utf-8')
        vals=[x['net_pips'] for x in trades]; equity=0; peak=0; dd=0
        for v in vals: equity+=v; peak=max(peak,equity); dd=max(dd,peak-equity)
        results[split]={'trades':len(vals),'net_pips':round(sum(vals),4),'expectancy_pips':round(sum(vals)/len(vals),4) if vals else None,'max_drawdown_pips':round(dd,4),'ledger_sha256':sha(ledger),'same_engine_replay':'MATCH'};hashes[split]=digest
    report={'timestamp':datetime.now(timezone.utc).isoformat(),'candidate_id':spec['candidate_id'],'decision':'RESEARCH_ONLY_NOT_VALIDATED','spec_sha256':sha(spec_path),'engine_sha256':sha(Path(__file__)),'data_sha256':hashes,'results':results,'limitations':['Specification timestamp and preregistration require independent verification.','News exposure, data completeness, broker costs, position sizing and account rules unverified.','Same-engine replay is not independent reproduction.','Pips are not account P&L or evidence of future returns.'],'live_trading':False}
    (out/'report.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8'); return report

if __name__=='__main__': print(json.dumps(run(),indent=2))
