#!/usr/bin/env python3
"""Bounded background scheduler for safe TRILLZZ research tasks only."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "autopilot.json"
PENDING = ROOT / "queue" / "pending"
RUNTIME = ROOT / "evidence" / "runtime"


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.name == 'heartbeat.json':
        value['timestamp'] = utc_now()
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def state_path() -> Path:
    return RUNTIME / "autopilot-state.json"


def run_once() -> int:
    config = load(CONFIG)
    state = load(state_path()) if state_path().exists() else {"day": today(), "calls": 0, "failures": 0}
    if state.get("day") != today():
        state = {"day": today(), "calls": 0, "failures": 0}
    heartbeat = {"timestamp": utc_now(), "enabled": config["enabled"], "live_trading": False, "broker_access": False,
                 "demo_orders": False, "calls_today": state["calls"], "status": "idle"}
    if config.get("enabled") is False:
        if all(config.get(key) is False for key in ("live_trading", "broker_access", "demo_orders")):
            try:
                prepared = subprocess.run([sys.executable, "-B", str(ROOT / "workers" / "tradez_prepare.py")],
                                          cwd=ROOT, capture_output=True, text=True, timeout=30, check=True)
                receipt = json.loads(prepared.stdout)
                if not isinstance(receipt, dict):
                    raise ValueError("invalid preparation receipt")
                heartbeat["offline_preparation"] = {"status": receipt.get("status", "UNKNOWN"),
                                                    "market_backtests": 0}
            except (OSError, ValueError, subprocess.SubprocessError):
                heartbeat["offline_preparation"] = {"status": "PREPARATION_FAILED", "market_backtests": 0}
        heartbeat["status"] = "offline_handoff_running"
        write(RUNTIME / "heartbeat.json", heartbeat)
        try:
            handoff = subprocess.run([sys.executable, "-B", str(ROOT / "workers" / "offline_handoff.py")],
                                     cwd=ROOT, capture_output=True, text=True, timeout=180)
            if handoff.returncode:
                heartbeat["offline_handoff"] = {"status": "FAILED", "error": handoff.stderr[-1000:]}
            else:
                heartbeat["offline_handoff"] = json.loads(handoff.stdout)
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            heartbeat["offline_handoff"] = {"status": "FAILED", "error": str(error)}
        write(RUNTIME / "heartbeat.json", heartbeat)
        try:
            subprocess.run([sys.executable, '-B', str(ROOT / 'workers' / 'control_room_sync.py')],
                           cwd=ROOT, capture_output=True, text=True, timeout=30, check=True)
        except (OSError, subprocess.SubprocessError):
            heartbeat['dashboard_publish'] = 'FAILED'
            write(RUNTIME / 'heartbeat.json', heartbeat)
    heartbeat['status'] = 'orchestrating'
    write(RUNTIME / 'heartbeat.json', heartbeat)
    try:
        orchestration = subprocess.run([sys.executable, str(ROOT / "workers" / "orchestrator.py")], cwd=ROOT, capture_output=True, text=True, timeout=30)
        if orchestration.returncode:
            heartbeat['orchestrator_warning'] = 'Orchestrator failed: ' + orchestration.stderr[-1000:]
    except subprocess.TimeoutExpired:
        heartbeat['orchestrator_warning'] = 'Orchestrator timed out; previously queued research may continue.'
    heartbeat['status'] = 'testing_pipeline_running'
    write(RUNTIME / 'heartbeat.json', heartbeat)
    try:
        pipeline = subprocess.run([sys.executable, str(ROOT / "workers" / "testing_pipeline.py")], cwd=ROOT, capture_output=True, text=True, timeout=180)
        if pipeline.returncode:
            heartbeat.update({"status": "testing_pipeline_failed", "error": pipeline.stderr[-2000:]})
            write(RUNTIME / "heartbeat.json", heartbeat); write(state_path(), state); return 1
    except subprocess.TimeoutExpired:
        heartbeat.update({"status": "testing_pipeline_timed_out", "error": "Research pipeline exceeded 180 seconds."})
        write(RUNTIME / "heartbeat.json", heartbeat); write(state_path(), state); return 1
    heartbeat['status'] = 'idle'
    if not config["enabled"] or state["failures"] >= config["max_consecutive_failures"]:
        heartbeat["status"] = "circuit_breaker"
        write(RUNTIME / "heartbeat.json", heartbeat); write(state_path(), state); return 0
    def priority(path: Path) -> tuple[int, str]:
        task = load(path)
        worker = task.get("worker")
        return (0 if worker == "reviewer" else 1 if worker == "windows_local" else 2, path.name)
    for path in sorted(PENDING.glob("*.json"), key=priority):
        if path.name == "README.md": continue
        task = load(path)
        if task.get("status") != "pending" or not task.get("autorun", False): continue
        if task.get("worker") not in config["allowed_workers"] or task.get("requires_live_action") or task.get("requires_spend"):
            continue
        if task.get("worker") in {"claude_code", "reviewer"} and config.get("max_model_calls_per_day") is not None and state["calls"] >= config["max_model_calls_per_day"]:
            heartbeat.update({"status": "model_budget_reached", "calls_today": state["calls"]})
            continue
        heartbeat.update({"status": "dispatching", "task_id": task.get("task_id")})
        write(RUNTIME / "heartbeat.json", heartbeat)
        completed = ROOT / "queue" / "completed" / path.name
        completed.parent.mkdir(parents=True, exist_ok=True)
        used_model_call = False
        if task.get("worker") == "reviewer":
            result = subprocess.run([sys.executable, str(ROOT / "controller.py"), "review", task["review_source"], "--allow-api", "--provider", "anthropic"], cwd=ROOT, text=True, capture_output=True, timeout=180)
            used_model_call = True
        elif task.get("worker") == "windows_local" and task.get("local_action") in {"data_inventory", "coverage_audit", "logic_audit", "data_contract", "decision_ledger", "adapter_contract", "free_data_pilot", "histdata_pilot"}:
            if task["local_action"] == "logic_audit":
                result = subprocess.run([sys.executable, str(ROOT / "workers" / "logic_audit.py"), "--source", task["review_source"], "--task-id", task["task_id"]], cwd=ROOT, text=True, capture_output=True, timeout=180)
            elif task["local_action"] == "data_contract":
                result = subprocess.run([sys.executable, str(ROOT / "workers" / "data_contract.py"), task["candidate_source"]], cwd=ROOT, text=True, capture_output=True, timeout=180)
            elif task["local_action"] == "decision_ledger":
                result = subprocess.run([sys.executable, str(ROOT / "workers" / "decision_ledger.py"), task["review_source"], task["candidate_source"]], cwd=ROOT, text=True, capture_output=True, timeout=180)
            elif task["local_action"] == "adapter_contract":
                result = subprocess.run([sys.executable, str(ROOT / "workers" / "strategy_adapter_contract.py"), task["candidate_source"]], cwd=ROOT, text=True, capture_output=True, timeout=180)
            elif task["local_action"] == "free_data_pilot":
                result = subprocess.run([sys.executable, str(ROOT / "workers" / "free_data_pilot.py")], cwd=ROOT, text=True, capture_output=True, timeout=1950)
            elif task["local_action"] == "histdata_pilot":
                result = subprocess.run([sys.executable, str(ROOT / "workers" / "histdata_pilot.py")], cwd=ROOT, text=True, capture_output=True, timeout=1950)
            else:
                script = "data_inventory.py" if task["local_action"] == "data_inventory" else "coverage_audit.py"
                result = subprocess.run([sys.executable, str(ROOT / "workers" / script), "--workspace", task["working_directory"], "--task-id", task["task_id"]], cwd=ROOT, text=True, capture_output=True, timeout=180)
        else:
            result = subprocess.run([sys.executable, str(ROOT / "controller.py"), "dispatch", str(path), "--allow-api"], cwd=ROOT, text=True, capture_output=True, timeout=180)
            used_model_call = True
        if result.returncode == 0:
            if used_model_call:
                state["calls"] += 1
            task["status"] = "submitted_for_review"
            # A second scheduler pass can finish the same work first.  Treat that
            # as a harmless duplicate, never as a reason to stop autonomy.
            if path.exists():
                write(completed, task)
                try:
                    path.unlink()
                except FileNotFoundError:
                    heartbeat.update({"status": "duplicate_completion_skipped", "task_id": task.get("task_id")})
            else:
                heartbeat.update({"status": "duplicate_completion_skipped", "task_id": task.get("task_id")})
            state["failures"] = 0
            heartbeat.update({"status": "completed", "task_id": task.get("task_id"), "calls_today": state["calls"]})
        else:
            state["failures"] += 1
            heartbeat.update({"status": "blocked", "task_id": task.get("task_id"), "calls_today": state["calls"]})
        write(RUNTIME / "last-run.json", {"timestamp": utc_now(), "task_id": task.get("task_id"), "exit_code": result.returncode, "stdout": result.stdout[-12000:], "stderr": result.stderr[-4000:]})
        break
    write(RUNTIME / "heartbeat.json", heartbeat); write(state_path(), state)
    subprocess.run([sys.executable, str(ROOT / "workers" / "control_room_sync.py")], cwd=ROOT, capture_output=True, text=True, timeout=30)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--once", action="store_true")
    args = parser.parse_args(); raise SystemExit(run_once())
