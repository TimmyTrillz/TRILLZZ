#!/usr/bin/env python3
"""Inspect source tick hours for unresolved gaps; never manufacture replacement bars."""
import hashlib,json,lzma,struct,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def probe(symbol,stamp):
 dt=datetime.fromisoformat(stamp.replace('Z','+00:00')).astimezone(timezone.utc)
 url=f'https://datafeed.dukascopy.com/datafeed/{symbol}/{dt.year}/{dt.month-1:02d}/{dt.day:02d}/{dt.hour:02d}h_ticks.bi5'
 folder=ROOT/'data'/'gap-probes';folder.mkdir(parents=True,exist_ok=True);path=folder/f'{symbol}_{dt:%Y%m%d_%H}.bi5'
 cmd=['powershell','-NoProfile','-Command',f"Invoke-WebRequest -UseBasicParsing -Uri '{url}' -OutFile '{path}'"]
 result=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
 if result.returncode:raise RuntimeError((result.stderr or result.stdout)[-500:])
 raw=path.read_bytes(); ticks=[]
 if raw:
  unpacked=lzma.decompress(raw)
  if len(unpacked)%20:raise ValueError('unexpected tick record size')
  for ms,ask,bid,av,bv in struct.iter_unpack('>IIIff',unpacked):
   if ms>=3600000 or ask<bid or bid==0:raise ValueError('invalid tick')
   if dt.minute*60000 <= ms < (dt.minute+15)*60000: ticks.append((ms,ask,bid))
 rec={'timestamp':datetime.now(timezone.utc).isoformat(),'symbol':symbol,'interval_utc':dt.isoformat(),'source_url':url,'sha256':hashlib.sha256(raw).hexdigest(),'hour_bytes':len(raw),'interval_tick_count':len(ticks),'decision':'SOURCE_TICKS_PRESENT_REQUIRES_PARITY_REVIEW' if ticks else 'NO_SOURCE_TICKS_FOUND_NOT_PROOF_OF_CLOSURE','limitations':['Dukascopy is the upstream source of EVTradeLabs data, not independent corroboration.','An empty hour or interval does not prove the market was closed.'],'live_trading':False}
 if ticks:rec['first_tick']=ticks[0];rec['last_tick']=ticks[-1]
 target=ROOT/'evidence'/'gap-probes'/f'{symbol}_{dt:%Y%m%d_%H%M}.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(rec,indent=2)+'\n',encoding='utf-8');return rec
if __name__=='__main__':print(json.dumps(probe(sys.argv[1],sys.argv[2]),indent=2))
