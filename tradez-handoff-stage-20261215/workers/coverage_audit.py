#!/usr/bin/env python3
"""Read canonical CSV coverage without changing any market-data file."""
from __future__ import annotations
import argparse, csv, json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
def main() -> int:
    p=argparse.ArgumentParser(); p.add_argument('--workspace',type=Path,required=True); p.add_argument('--task-id',required=True); a=p.parse_args()
    files=[]
    for f in sorted((a.workspace/'QS10_MARKET_DATA_HISTDATA'/'canonical').glob('**/*_BID_ASK.csv')):
        with f.open(encoding='utf-8',newline='') as h: rows=list(csv.reader(h))
        header=rows[0] if rows else []; data=rows[1:]
        files.append({'file':str(f.relative_to(a.workspace)),'header':header,'rows':len(data),'first_row':data[0] if data else None,'last_row':data[-1] if data else None})
    out={'timestamp':datetime.now(timezone.utc).isoformat(),'task_id':a.task_id,'mode':'read_only','files':files,'live_trading':False,'demo_orders':False,'broker_access':False}
    target=ROOT/'evidence'/'data-coverage'/f'{a.task_id}.json';target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8');print(json.dumps(out,indent=2));return 0
if __name__=='__main__': raise SystemExit(main())
