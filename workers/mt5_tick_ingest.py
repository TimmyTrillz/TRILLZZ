#!/usr/bin/env python3
"""Normalize explicitly time-zoned MT5 bid/ask tick exports into canonical M15 bars."""
from __future__ import annotations
import argparse,csv,hashlib,json
from datetime import datetime,timezone,timedelta
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REQUIRED={'timestamp','bid','ask'}
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--input',type=Path,required=True);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--symbol',required=True);a=p.parse_args()
 manifest=json.loads(a.manifest.read_text(encoding='utf-8'));offset=manifest.get('server_utc_offset_minutes')
 bars={};bad=[]
 with a.input.open(encoding='utf-8',newline='') as f:
  reader=csv.DictReader(f)
  fields=set(reader.fieldnames or [])
  if not {'bid','ask'}.issubset(fields) or not ({'timestamp'}<=fields or {'timestamp_utc'}<=fields):raise SystemExit('tick export requires timestamp or timestamp_utc plus bid,ask headers')
  for number,row in enumerate(reader,2):
   try:
    if row.get('timestamp_utc'):
     # MT5 formats UTC labels as YYYY.MM.DD HH:MM:SS.  Preserve the explicit
     # UTC meaning from the collector header while accepting that native form.
     text=row['timestamp_utc'].strip()
     if len(text)>=10 and text[4]=='.' and text[7]=='.':text=text[:10].replace('.','-')+text[10:]
     stamp=datetime.fromisoformat(text.replace('Z','+00:00')).astimezone(timezone.utc)
    else:
     if not isinstance(offset,int):raise ValueError('manifest requires integer server_utc_offset_minutes for server timestamps')
     local=datetime.fromisoformat(row['timestamp'].replace('Z','+00:00')).replace(tzinfo=None)
     stamp=(local-timedelta(minutes=offset)).replace(tzinfo=timezone.utc)
    bid=float(row['bid']);ask=float(row['ask'])
    if bid<=0 or ask<=0 or ask<bid:raise ValueError('invalid quote')
   except Exception as exc:
    bad.append({'line':number,'error':str(exc)});continue
   bucket=stamp.replace(minute=stamp.minute-stamp.minute%15,second=0,microsecond=0)
   b=bars.setdefault(bucket,{'open_bid':bid,'high_bid':bid,'low_bid':bid,'close_bid':bid,'open_ask':ask,'high_ask':ask,'low_ask':ask,'close_ask':ask})
   b['high_bid']=max(b['high_bid'],bid);b['low_bid']=min(b['low_bid'],bid);b['close_bid']=bid
   b['high_ask']=max(b['high_ask'],ask);b['low_ask']=min(b['low_ask'],ask);b['close_ask']=ask
 if bad or not bars:raise SystemExit(json.dumps({'decision':'NO_GO','bad_rows':bad[:10],'bar_count':len(bars)}))
 out=ROOT/'data'/'mt5-export'/'canonical'/f'{a.symbol.upper()}_{a.input.stem}_M15.csv';out.parent.mkdir(parents=True,exist_ok=True)
 if out.exists():raise SystemExit('refusing overwrite of canonical MT5 data')
 cols=['timestamp_utc','open_bid','high_bid','low_bid','close_bid','open_ask','high_ask','low_ask','close_ask']
 with out.open('w',newline='',encoding='utf-8') as f:
  writer=csv.DictWriter(f,fieldnames=cols);writer.writeheader()
  for stamp,b in sorted(bars.items()):writer.writerow({'timestamp_utc':stamp.strftime('%Y-%m-%dT%H:%M:%SZ'),**b})
 report={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'CANONICALIZED_FOR_PROVENANCE_REVIEW','symbol':a.symbol.upper(),'raw_sha256':digest(a.input),'canonical_sha256':digest(out),'server_utc_offset_minutes':offset,'bars':len(bars),'output':str(out.relative_to(ROOT)),'limitations':['MT5 export is not broker-parity certification','A provenance package and full coverage audit remain required'],'live_trading':False,'demo_orders':False,'broker_access':False}
 target=ROOT/'evidence'/'mt5-data-ingest'/f'{a.symbol.upper()}.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
