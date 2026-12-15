#!/usr/bin/env python3
"""Validate EV bid/ask bars and create research-only canonical yearly files."""
import csv, gzip, hashlib, json, math, os, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ('o','h','l','c','ao','ah','al','ac','v')

def audit(source, symbol, year):
    raw = source.read_bytes()
    rows = json.loads(gzip.decompress(raw))
    if not isinstance(rows, list) or not rows:
        raise ValueError('empty or invalid dataset')
    outdir = ROOT / 'data' / 'evtradelabs' / 'canonical'
    outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / f'{symbol}_{year}_M15.csv'
    fd, temporary = tempfile.mkstemp(prefix=target.name, suffix='.tmp', dir=outdir, text=True)
    previous = None
    try:
        with os.fdopen(fd, 'w', newline='', encoding='utf-8') as handle:
            writer = csv.writer(handle)
            writer.writerow(['timestamp_utc','bid_open','bid_high','bid_low','bid_close','ask_open','ask_high','ask_low','ask_close','volume'])
            for number, row in enumerate(rows, 1):
                ts = int(row['ts'])
                dt = datetime.fromtimestamp(ts, timezone.utc)
                values = [float(row[k]) for k in FIELDS]
                o,h,l,c,ao,ah,al,ac,v = values
                if dt.year != year or ts % 900 or (previous is not None and ts <= previous):
                    raise ValueError(f'row {number}: invalid year, alignment, order or duplicate')
                if not all(math.isfinite(x) for x in values) or min(o,h,l,c,ao,ah,al,ac) <= 0 or v < 0:
                    raise ValueError(f'row {number}: invalid price or volume')
                if not (l <= min(o,c) <= max(o,c) <= h and al <= min(ao,ac) <= max(ao,ac) <= ah and ao >= o and ac >= c):
                    raise ValueError(f'row {number}: invalid OHLC or crossed open/close')
                writer.writerow([dt.isoformat().replace('+00:00','Z'), *values]); previous = ts
        os.replace(temporary, target)
    except Exception:
        if os.path.exists(temporary): os.unlink(temporary)
        raise
    report={'decision':'RESEARCH_CANONICALIZED','symbol':symbol,'year':year,'rows':len(rows),'source_sha256':hashlib.sha256(raw).hexdigest(),'canonical_sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'first_utc':datetime.fromtimestamp(int(rows[0]['ts']),timezone.utc).isoformat(),'last_utc':datetime.fromtimestamp(previous,timezone.utc).isoformat(),'limitations':['Bar data cannot establish intrabar execution order; missing-session completeness and broker parity remain unverified.'],'file':str(target.relative_to(ROOT))}
    evidence=ROOT/'evidence'/'ev-canonical';evidence.mkdir(parents=True,exist_ok=True)
    (evidence/f'{symbol}_{year}.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report

if __name__ == '__main__':
    source=Path(sys.argv[1]); print(json.dumps(audit(source,sys.argv[2].upper(),int(sys.argv[3]))))
