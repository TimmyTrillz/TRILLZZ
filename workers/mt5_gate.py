#!/usr/bin/env python3
"""Gate MT5 compilation/testing behind audited evidence; default is inspection only."""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
METAEDITOR = Path(os.environ.get("TRILLZZ_METAEDITOR_PATH", r"C:\Program Files\MetaTrader 5\MetaEditor64.exe"))
TERMINAL = Path(os.environ.get("TRILLZZ_MT5_PATH", r"C:\Program Files\MetaTrader 5\terminal64.exe"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("task", type=Path, help="Audited MT5 build/test task JSON")
    parser.add_argument("--execute", action="store_true", help="Reserved: execution stays disabled until a separate audited MT5 adapter is approved.")
    args = parser.parse_args()
    task = json.loads(args.task.read_text(encoding="utf-8"))
    approved = task.get("audit_decision") == "CANDIDATE" and task.get("independent_replay_passed") is True
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "task_id": task.get("task_id"),
        "mode": "inspection_only",
        "metaeditor_found": METAEDITOR.exists(),
        "mt5_terminal_found": TERMINAL.exists(),
        "audit_gate_passed": approved,
        "broker_access": False,
        "demo_orders": False,
        "live_trading": False,
        "decision": "READY_FOR_AUDITED_MT5_ADAPTER" if approved else "BLOCKED",
        "reason": "No compile/test command executed. A candidate must pass independent replay before MetaEditor or Strategy Tester automation is enabled."
    }
    output = ROOT / "evidence" / "mt5-gate" / f"{task.get('task_id', 'unknown')}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))
    return 0 if approved else 1


if __name__ == "__main__":
    raise SystemExit(main())
