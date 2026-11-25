#!/usr/bin/env python3
"""TRILLZZ local Windows worker: evidence-first, dry-run by default.

It reads a bounded task from queue/pending, rejects unsafe/unapproved work, and
writes a machine-readable handoff record. Enabling command execution requires a
separate approved runner configuration; broker and live-trading actions remain
blocked by design.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUEUE = ROOT / "queue" / "pending"
EVIDENCE = ROOT / "evidence" / "local-worker"
CONFIG = ROOT / "config" / "allowed-roots.json"


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def reject_reason(task: dict, policy: dict) -> str | None:
    text = json.dumps(task).lower()
    if task.get("requires_live_action") or task.get("requires_spend"):
        return "Task requests a live action or spending."
    if any(term in text for term in policy["prohibited_terms"]):
        return "Task contains a prohibited financial or broker action."
    target = task.get("working_directory")
    if target:
        target_path = Path(target).resolve()
        allowed = [Path(root).resolve() for root in policy["allowed_roots"]]
        if not any(root == target_path or root in target_path.parents for root in allowed):
            return "Task working directory is outside an approved local root."
    command = task.get("command")
    if command and not any(re.match(rf"^{re.escape(name)}(?:\\s|$)", command, re.I) for name in policy["allowed_commands"]):
        return "Task command is not on the approved command allowlist."
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("task", type=Path, help="Path to a queued task JSON file")
    parser.add_argument("--execute", action="store_true", help="Reserved for an approved future runner; dry-run is the only implemented mode.")
    args = parser.parse_args()
    task = load_json(args.task)
    policy = load_json(CONFIG)
    reason = reject_reason(task, policy)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "task_id": task.get("task_id"),
        "worker": "windows_local",
        "mode": "dry_run",
        "decision": "REJECTED" if reason else "READY_FOR_APPROVED_RUNNER",
        "reason": reason or "Task passed local path and command safety checks; no command was executed.",
    }
    output = EVIDENCE / f"{task.get('task_id', 'unknown')}-local-worker.json"
    output.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record, indent=2))
    return 1 if reason else 0


if __name__ == "__main__":
    raise SystemExit(main())
