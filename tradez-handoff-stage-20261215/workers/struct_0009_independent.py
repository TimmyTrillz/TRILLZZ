"""Independent Decimal reconstruction of the frozen 0009 M15 rules."""
from datetime import datetime, timedelta
from decimal import Decimal as D

def replay(rows):
    trades=[]; eligible=0
    for i in range(5,len(rows)-2):
        r=rows[i]; t=datetime.fromisoformat(r['timestamp_utc'].replace('Z','+00:00'))
        if t.weekday()>4 or (t.hour,t.minute)!=(7,0): continue
        window=rows[i-5:i+2]
        times=[datetime.fromisoformat(x['timestamp_utc'].replace('Z','+00:00')) for x in window]
        if any(b-a!=timedelta(minutes=15) for a,b in zip(times,times[1:])): continue
        eligible+=1
        moves=[D(x['bid_close'])-D(x['bid_open']) for x in window[1:5]]
        side='short' if all(x>0 for x in moves) else 'long' if all(x<0 for x in moves) else None
        if not side: continue
        entry=D(r['ask_open'] if side=='long' else r['bid_open'])+(D('.00008') if side=='long' else -D('.00008'))
        exit_=D(rows[i+1]['bid_open'] if side=='long' else rows[i+1]['ask_open'])+(-D('.00008') if side=='long' else D('.00008'))
        net=(exit_-entry)/D('.0001')*(1 if side=='long' else -1)-D('1.2')
        trades.append({'entry_utc':r['timestamp_utc'],'exit_utc':rows[i+1]['timestamp_utc'],'side':side,'entry':float(entry),'exit':float(exit_),'net_pips':float(net)})
    return trades,eligible
