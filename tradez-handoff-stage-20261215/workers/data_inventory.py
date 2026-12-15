#!/usr/bin/env python3
"""Read-only local data inventory for an approved TRILLZZ workspace."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--task-id", required=True)
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    canonical = workspace / "QS10_MARKET_DATA_HISTDATA" / "canonical"
    records = []
    for path in sorted(canonical.glob("**/*_BID_ASK.csv")) if canonical.exists() else []:
        audit = path.with_suffix(".audit.json")
        records.append({
            "relative_path": str(path.relative_to(workspace)),
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
            "audit_sidecar_present": audit.exists(),
        })
    zip_files = sorted(workspace.rglob("*.zip"))
    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "task_id": args.task_id,
        "workspace": str(workspace),
        "mode": "read_only",
        "canonical_bid_ask_files": records,
        "source_archives_present": [{"relative_path": str(path.relative_to(workspace)), "bytes": path.stat().st_size} for path in zip_files],
        "findings": [
            "Inventory does not certify market-data completeness, provider authenticity, or broker execution parity.",
            "No file in the workspace was modified."
        ],
        "live_trading": False,
        "demo_orders": False,
        "broker_access": False
    }
    output = ROOT / "evidence" / "data-inventory" / f"{args.task_id}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
