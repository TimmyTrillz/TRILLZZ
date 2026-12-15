#!/usr/bin/env python3
"""Download and normalize a free historical economic calendar without inventing events.

This is deliberately research/provenance input only.  It records the source
hash and its known snapshot limitations; it never represents the calendar as
point-in-time news knowledge or a broker execution signal.
"""
from __future__ import annotations
import csv, hashlib, json, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
URL = 'https://huggingface.co/datasets/Ehsanrs2/Forex_Factory_Calendar/resolve/main/forex_factory_cache.csv'
SOURCE = 'Community historical Forex Factory snapshot via Hugging Face (2007-01-01 to 2025-04-07)'
RAW = ROOT / 'data' / 'calendar' / 'raw' / 'forex_factory_cache.csv'
OUT = ROOT / 'data' / 'calendar' / 'forex_factory_historical_2007_2025.json'
EVIDENCE = ROOT / 'evidence' / 'calendar-ingest' / 'forex_factory_historical_2007_2025.json'
TARGET = {'USD', 'EUR', 'GBP', 'JPY', 'AUD'}

def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def download() -> None:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    # PowerShell's Windows web stack works with this public dataset where
    # minimal Python clients can be rate-limited.  No account or credential.
    command = [
        'powershell', '-NoProfile', '-Command',
        "Invoke-WebRequest -UseBasicParsing -Uri '" + URL + "' -OutFile '" + str(RAW) + "'",
    ]
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=180)
    if result.returncode != 0 or not RAW.is_file() or RAW.stat().st_size < 1024:
        raise SystemExit('historical calendar download failed: ' + (result.stderr or result.stdout).strip()[-500:])

def normalize() -> dict:
    rows = []
    with RAW.open(encoding='utf-8-sig', newline='') as handle:
        for n, row in enumerate(csv.DictReader(handle), 2):
            currency = (row.get('Currency') or '').strip().upper()
            timestamp = (row.get('DateTime') or '').strip()
            event = (row.get('Event') or '').strip()
            if currency not in TARGET or not timestamp or not event:
                continue
            try:
                parsed = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
                if parsed.tzinfo is None:
                    continue
                instant = parsed.astimezone(timezone.utc)
            except ValueError:
                continue
            rows.append({
                'timestamp_utc': instant.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'timestamp_source': timestamp,
                'source_local_midnight_requires_review': parsed.hour == 0 and parsed.minute == 0 and parsed.second == 0,
                'country': currency,
                'event': event,
                'importance': (row.get('Impact') or '').strip(),
                'source': SOURCE,
                'source_row': n,
            })
    rows.sort(key=lambda x: x['timestamp_utc'])
    if not rows:
        raise SystemExit('historical calendar contained no usable target-currency timestamped events')
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, indent=2) + '\n', encoding='utf-8')
    evidence = {
        'timestamp': datetime.now(timezone.utc).isoformat(),
        'decision': 'CALENDAR_INGESTED_FOR_RESEARCH_PROVENANCE_ONLY',
        'source_url': URL,
        'source_description': SOURCE,
        'source_sha256': digest(RAW),
        'events': len(rows),
        'currencies': sorted(TARGET),
        'first_utc': rows[0]['timestamp_utc'],
        'last_utc': rows[-1]['timestamp_utc'],
        'output': str(OUT.relative_to(ROOT)),
        'limitations': [
            'Community snapshot, not an official point-in-time release archive.',
            'Snapshot ends 2025-04-07 and may be incomplete or retrospectively revised.',
            'It may support conservative news-exclusion research only; no live or funded decision is authorized from it.',
        ],
        'live_trading': False, 'demo_orders': False, 'broker_access': False,
    }
    EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE.write_text(json.dumps(evidence, indent=2) + '\n', encoding='utf-8')
    return evidence

if __name__ == '__main__':
    if '--refresh' in sys.argv or not RAW.exists():
        download()
    print(json.dumps(normalize(), indent=2))
