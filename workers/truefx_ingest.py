#!/usr/bin/env python3
"""Ingest a user-downloaded TrueFX monthly tick archive without any login/API.

TrueFX historical downloads are monthly CSV/ZIP files.  This worker only reads
files already placed in data/truefx/inbox; it never logs in, accepts terms, or
downloads from TrueFX.  It accepts the documented four-field GMT layout:
pair,timestamp,bid,ask.  Bad rows fail the entire file rather than being guessed.
"""
from __future__ import annotations
import argparse, csv, gzip, hashlib, io, json, zipfile, math, re
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
def lines(path):
 if path.suffix.lower()=='.zip':
  with zipfile.ZipFile(path) as z:
   members=[n for n in z.namelist() if not n.endswith('/')]
   if len(members)!=1: raise ValueError('archive must contain exactly one CSV')
   yield from io.TextIOWrapper(z.open(members[0]),encoding='utf-8',newline='')
 elif path.suffix.lower()=='.gz':
  with gzip.open(path,'rt',encoding='utf-8',newline='') as f: yield from f
 else:
  with path.open(encoding='utf-8',newline='') as f: yield from f
def stamp(value):
 # TrueFX uses e.g. 20240102 00:00:00.123 and declares timestamps as GMT.
 return datetime.strptime(value.strip(),'%Y%m%d %H:%M:%S.%f').replace(tzinfo=timezone.utc)
def main():
 ap=argparse.ArgumentParser(); ap.add_argument('archive',type=Path); ap.add_argument('--symbol',required=True); a=ap.parse_args()
 source=a.archive.resolve()
 if not source.is_file(): raise SystemExit('archive does not exist')
 symbol=a.symbol.upper().replace('/','')
 bars={}; errors=[]; count=0; last_timestamp=None
 month=re.search(r'(\d{4})-(\d{2})',source.stem)
 for number,row in enumerate(csv.reader(lines(source)),1):
  try:
   if len(row)!=4: raise ValueError('expected four columns')
   pair,when,bid,ask=[x.strip() for x in row]
   if pair.upper().replace('/','')!=symbol: raise ValueError('unexpected symbol')
   t=stamp(when); b=float(bid); q=float(ask)
   if not math.isfinite(b) or not math.isfinite(q) or b<=0 or q<=0 or q<b: raise ValueError('invalid bid/ask')
   if month and (t.year,t.month)!=(int(month.group(1)),int(month.group(2))): raise ValueError('timestamp outside archive month')
   if last_timestamp is not None and t<last_timestamp: raise ValueError('timestamps out of order')
   last_timestamp=t
   bucket=t.replace(minute=t.minute-t.minute%15,second=0,microsecond=0)
   x=bars.setdefault(bucket,[b,b,b,b,q,q,q,q]); x[1]=max(x[1],b);x[2]=min(x[2],b);x[3]=b;x[5]=max(x[5],q);x[6]=min(x[6],q);x[7]=q;count+=1
  except Exception as exc:
   errors.append({'line':number,'error':str(exc)})
   if len(errors)>=10: break
 if errors or not bars: raise SystemExit(json.dumps({'decision':'NO_GO','errors':errors,'ticks':count}))
 out=ROOT/'data'/'truefx'/'canonical'/f'{symbol}_{source.stem}_M15.csv';out.parent.mkdir(parents=True,exist_ok=True)
 if out.exists(): raise SystemExit('refusing overwrite of canonical data')
 with out.open('w',newline='',encoding='utf-8') as f:
  w=csv.writer(f);w.writerow(['timestamp_utc','open_bid','high_bid','low_bid','close_bid','open_ask','high_ask','low_ask','close_ask'])
  for t,x in sorted(bars.items()):w.writerow([t.strftime('%Y-%m-%dT%H:%M:%SZ'),*x])
 report={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'CANONICALIZED_FOR_PROVENANCE_REVIEW','source':'TrueFX user-downloaded archive','source_sha256':digest(source),'symbol':symbol,'ticks':count,'bars':len(bars),'timezone':'GMT/UTC declared by source','output':str(out.relative_to(ROOT)),'limitations':['The ingestion worker did not log in or download; it only read the local archive','Indicative source; broker-parity and full-coverage audits remain required'],'live_trading':False,'demo_orders':False,'broker_access':False}
 target=ROOT/'evidence'/'truefx-data-ingest'/f'{symbol}_{source.stem}.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report,indent=2))
if __name__=='__main__': main()
