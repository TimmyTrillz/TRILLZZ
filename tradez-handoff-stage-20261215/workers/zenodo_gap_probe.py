#!/usr/bin/env python3
"""Inspect published research tick archives; never merge unverified prices."""
import csv,hashlib,json,subprocess,sys,zipfile
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
FILES={'2020':('TickData_download_200918_to_210329.zip','0534e0970717f4ca0bbc234666ae7bbe'),'2021':('Tickdata_download_210329_to_210927.zip','974a8c8606f6db59f9473243b0f99c77')}
def probe(year):
 name,md5=FILES[year];folder=ROOT/'data'/'gap-probes'/'zenodo';folder.mkdir(parents=True,exist_ok=True);path=folder/name
 if not path.exists():
  url='https://zenodo.org/records/7411148/files/'+name+'?download=1'
  result=subprocess.run(['powershell','-NoProfile','-Command',f"Invoke-WebRequest -UseBasicParsing -Uri '{url}' -OutFile '{path}'"],capture_output=True,text=True,timeout=240)
  if result.returncode:raise RuntimeError((result.stderr or result.stdout)[-500:])
 h=hashlib.md5()
 with path.open('rb') as f:
  for chunk in iter(lambda:f.read(1048576),b''):h.update(chunk)
 if h.hexdigest()!=md5:raise ValueError('archive checksum mismatch')
 with zipfile.ZipFile(path) as z:
  names=[{'name':x.filename,'bytes':x.file_size} for x in z.infolist() if Path(x.filename).name.lower().startswith('audusd') and x.filename.lower().endswith('.txt')]
  if len(names)!=1: raise ValueError('expected one AUDUSD data member')
  observed=[]; needle='12/24/2020,' if year=='2020' else '04/05/2021,'
  with z.open(names[0]['name']) as stream:
   for rawline in stream:
    line=rawline.decode('utf-8',errors='strict').strip()
    if line.startswith(needle):
     fields=line.split(',')
     if ('21:00:00'<=fields[1]<'23:00:00'):observed.append(fields[1])
 record={'timestamp':datetime.now(timezone.utc).isoformat(),'archive':name,'md5':h.hexdigest(),'source':'https://zenodo.org/records/7411148','audusd_members':names,'archive_date':needle[:-1],'observations_21_to_23_archive_time':len(observed),'first_archive_time':observed[0] if observed else None,'last_archive_time':observed[-1] if observed else None,'decision':'ARCHIVE_INSPECTED_RESEARCH_ONLY','limitations':['Price type and timezone require independent confirmation.','Single-price archive is not an executable bid/ask replacement.']}
 out=ROOT/'evidence'/'gap-probes'/f'zenodo_{year}.json';out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(record,indent=2)+'\n',encoding='utf-8');return record
if __name__=='__main__':print(json.dumps(probe(sys.argv[1]),indent=2))
