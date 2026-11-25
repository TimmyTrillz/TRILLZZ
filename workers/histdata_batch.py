#!/usr/bin/env python3
"""Resumable local batch for supplied HistData USDJPY archives."""
from __future__ import annotations
import subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DOWNLOADS=Path(r'C:\Users\joshp\Downloads')
def main():
 archives=sorted(DOWNLOADS.glob('HISTDATA_COM_ASCII_USDJPY_T2024*.zip'))
 for archive in archives:
  marker=ROOT/'evidence'/'histdata-data-ingest'/f'USDJPY_{archive.stem}.json'
  if marker.exists():continue
  run=subprocess.run([sys.executable,str(ROOT/'workers'/'histdata_tick_ingest.py'),'--symbol','USDJPY',str(archive)],cwd=ROOT,text=True,capture_output=True)
  (ROOT/'evidence'/'runtime'/'histdata-batch.log').open('a',encoding='utf-8').write(f'{archive.name} exit={run.returncode}\n{run.stdout[-1000:]}\n{run.stderr[-1000:]}\n')
  if run.returncode:return run.returncode
 return 0
if __name__=='__main__':raise SystemExit(main())
