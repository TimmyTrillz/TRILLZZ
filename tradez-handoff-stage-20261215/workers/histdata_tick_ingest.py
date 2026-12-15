#!/usr/bin/env python3
"""Canonicalise local HistData Generic ASCII tick archives with declared EST clock."""
from __future__ import annotations
import argparse,csv,hashlib,io,json,zipfile
from datetime import datetime,timezone,timedelta
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; EST=timedelta(hours=5) # HistData declares fixed EST, no DST.
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def main():
 ap=argparse.ArgumentParser();ap.add_argument('archives',nargs='+',type=Path);ap.add_argument('--symbol',required=True);a=ap.parse_args();symbol=a.symbol.upper()
 for source in a.archives:
  with zipfile.ZipFile(source) as z:
   entries=[e for e in z.infolist() if e.filename.lower().endswith('.csv')]
   if len(entries)!=1:raise SystemExit(f'{source}: expected one CSV')
   bars={};ticks=0;bad=[]
   with io.TextIOWrapper(z.open(entries[0]),encoding='utf-8',newline='') as f:
    for line,row in enumerate(csv.reader(f),1):
     try:
      if len(row)!=4:raise ValueError('four fields required')
      local=datetime.strptime(row[0].strip(),'%Y%m%d %H%M%S%f');t=(local+EST).replace(tzinfo=timezone.utc);bid=float(row[1]);ask=float(row[2])
      if bid<=0 or ask<bid:raise ValueError('invalid bid/ask')
      k=t.replace(minute=t.minute-t.minute%15,second=0,microsecond=0);x=bars.setdefault(k,[bid,bid,bid,bid,ask,ask,ask,ask]);x[1]=max(x[1],bid);x[2]=min(x[2],bid);x[3]=bid;x[5]=max(x[5],ask);x[6]=min(x[6],ask);x[7]=ask;ticks+=1
     except Exception as exc:
      bad.append({'line':line,'error':str(exc)});
      if len(bad)>=10:break
  if bad or not bars:raise SystemExit(json.dumps({'source':str(source),'bad':bad,'ticks':ticks}))
  out=ROOT/'data'/'histdata'/'canonical'/f'{symbol}_{source.stem}_M15.csv';out.parent.mkdir(parents=True,exist_ok=True)
  if out.exists():continue
  with out.open('w',newline='',encoding='utf-8') as f:
   w=csv.writer(f);w.writerow(['timestamp_utc','open_bid','high_bid','low_bid','close_bid','open_ask','high_ask','low_ask','close_ask'])
   for t,x in sorted(bars.items()):w.writerow([t.strftime('%Y-%m-%dT%H:%M:%SZ'),*x])
  report={'timestamp':datetime.now(timezone.utc).isoformat(),'decision':'CANONICALIZED_FOR_PROVENANCE_REVIEW','source':'HistData Generic ASCII tick archive','source_sha256':sha(source),'symbol':symbol,'ticks':ticks,'bars':len(bars),'timezone_rule':'HistData declared fixed EST (UTC-05), no DST; converted to UTC','output':str(out.relative_to(ROOT)),'limitations':['Coverage must reach the configured multi-year threshold','Provider feed is not broker-execution parity certification'],'live_trading':False,'demo_orders':False,'broker_access':False}
  e=ROOT/'evidence'/'histdata-data-ingest'/f'{symbol}_{source.stem}.json';e.parent.mkdir(parents=True,exist_ok=True);e.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report))
if __name__=='__main__':main()
