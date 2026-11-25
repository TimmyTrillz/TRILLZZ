#!/usr/bin/env python3
"""Validate a worker result before a reviewer or dispatcher is allowed to use it."""
from __future__ import annotations

import json
import sys
from pathlib import Path

REQUIRED = {"task_id", "project", "source_revision", "summary", "claims", "evidence_paths", "tests_run", "blockers", "requires_spend", "requires_live_action"}

def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: validate_result.py path/to/result.json")
        return 2
    path = Path(sys.argv[1])
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"Invalid result file: {error}")
        return 2
    missing = sorted(REQUIRED - data.keys())
    if missing:
        print("Rejected: missing required fields: " + ", ".join(missing))
        return 1
    if data["requires_spend"] or data["requires_live_action"]:
        print("Blocked: result requests spending or a live action; require human escalation.")
        return 1
    if not data["source_revision"] or not data["evidence_paths"] or not data["tests_run"]:
        print("Rejected: evidence, source revision and tests run are all mandatory.")
        return 1
    print("Result schema passed. Submit to final review.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
