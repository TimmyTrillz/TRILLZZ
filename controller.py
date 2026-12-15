#!/usr/bin/env python3
"""Evidence-first TRILLZZ controller.

The controller owns the hand-off loop: queued task -> model worker -> evidence
record -> independent reviewer -> exact next task.  It deliberately has no
broker, terminal-trading, purchasing, or live-order capability.

Network model calls are opt-in per invocation.  `--dry-run` is the default and
is useful for proving the queue and safety gates without consuming credits.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PENDING = ROOT / "queue" / "pending"
EVIDENCE = ROOT / "evidence" / "controller"
PROJECTS = ROOT / "registry" / "projects.json"
PROMPT = ROOT / "prompts" / "final-reviewer.md"
RUNTIME = ROOT / "config" / "runtime.json"

UNSAFE = ("live trade", "broker login", "buy account", "funded account", "withdraw", "deposit")


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def secret(name: str) -> str | None:
    """Read a process variable, then the Windows user environment if needed.

    The registry fallback lets a worker launched from an already-open terminal
    see a key that was just saved for the current Windows user. The value is
    never logged or written to a file.
    """
    value = os.environ.get(name)
    if value:
        return value
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
                return winreg.QueryValueEx(key, name)[0]
        except (FileNotFoundError, OSError):
            return None
    return None


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def safe_task(task: dict) -> str | None:
    text = json.dumps(task).lower()
    if task.get("requires_live_action") or task.get("requires_spend"):
        return "Task requests live action or spending."
    if any(term in text for term in UNSAFE):
        return "Task contains a prohibited live-trading or financial action."
    return None


def error_text(exc: Exception) -> str:
    """Return provider diagnostics without printing any credential."""
    if isinstance(exc, urllib.error.HTTPError):
        try:
            body = exc.read().decode("utf-8", errors="replace")
            return f"HTTP {exc.code}: {body[:1200]}"
        except OSError:
            return f"HTTP {exc.code}: {exc.reason}"
    return str(exc)


def status() -> int:
    runtime = load(RUNTIME)
    projects = load(PROJECTS)["projects"]
    pending = [p.name for p in PENDING.glob("*.json") if p.name != "README.md"]
    print(json.dumps({
        "timestamp": now(),
        "mode": "dry_run" if runtime.get("dry_run", True) else "armed_no_live_trading",
        "connections": {
            "openai_key_present": bool(secret("OPENAI_API_KEY")),
            "anthropic_key_present": bool(secret("ANTHROPIC_API_KEY")),
            "broker_access": False,
            "live_trading": False,
        },
        "projects": [{"name": p["name"], "worker": p["worker"], "status": p["status"]} for p in projects],
        "pending_tasks": pending,
    }, indent=2))
    return 0


def call_anthropic(instruction: str, max_tokens: int = 1800) -> dict:
    key = secret("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not available to this process.")
    body = json.dumps({"model": os.environ.get("TRILLZZ_ANTHROPIC_MODEL", "claude-haiku-4-5-20251001"), "max_tokens": min(max_tokens, 2400),
                       "messages": [{"role": "user", "content": instruction}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", data=body, method="POST",
        headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as response:
        return json.loads(response.read().decode())


def call_openai(instruction: str) -> dict:
    key = secret("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("OPENAI_API_KEY is not available to this process.")
    body = json.dumps({"model": os.environ.get("TRILLZZ_OPENAI_MODEL", "gpt-5"), "input": instruction,
                       "max_output_tokens": 900}).encode()
    req = urllib.request.Request("https://api.openai.com/v1/responses", data=body, method="POST",
        headers={"Authorization": f"Bearer {key}", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as response:
        return json.loads(response.read().decode())


def dispatch(task_path: Path, allow_api: bool) -> int:
    task = load(task_path)
    problem = safe_task(task)
    record = {"timestamp": now(), "task_id": task.get("task_id"), "project": task.get("project"),
              "worker": task.get("worker"), "source_task": str(task_path.resolve().relative_to(ROOT)),
              "live_trading": False, "broker_access": False}
    if problem:
        record.update({"decision": "BLOCKED", "reason": problem})
    elif not allow_api:
        record.update({"decision": "READY_FOR_MODEL_CALL", "reason": "Dry run: no model call was made.", "mode": "dry_run"})
    else:
        contract = task.get("response_contract")
        contract_text = ""
        if contract == "json":
            required = task.get("required_fields", [])
            contract_text = (" Return ONLY one valid JSON object: no Markdown, no commentary, no code fence. "
                             f"It must include these non-empty top-level fields: {required}. ")
        instruction = ("You are a bounded TRILLZZ research worker." + contract_text + "Return factual deliverables, not a plan for future work. "
                       "Do not claim profitable trading, place orders, use broker credentials, spend money, or invent data.\n\nTASK:\n" + json.dumps(task, indent=2))
        try:
            result = call_anthropic(instruction, int(task.get("max_output_tokens", 1800))) if task.get("worker") == "claude_code" else call_openai(instruction)
            validation = {"valid": True}
            if contract == "json":
                text = "".join(block.get("text", "") for block in result.get("content", []) if block.get("type") == "text")
                if text.strip().startswith("```json") and text.strip().endswith("```"):
                    text = text.strip()[7:-3].strip()
                try:
                    artifact = json.loads(text)
                    missing = [field for field in task.get("required_fields", []) if field not in artifact or artifact[field] is None or artifact[field] == ""]
                    rendered = json.dumps(artifact).lower()
                    missing_literals = [literal for literal in task.get("required_literals", []) if not re.search(rf"\b{re.escape(literal.lower())}\b", rendered)]
                    prohibited_literals = [literal for literal in task.get("prohibited_literals", []) if re.search(rf"\b{re.escape(literal.lower())}\b", rendered)]
                    validation = {"valid": not missing and not missing_literals and not prohibited_literals,
                                  "missing_fields": missing, "missing_literals": missing_literals,
                                  "prohibited_literals": prohibited_literals}
                except json.JSONDecodeError as exc:
                    validation = {"valid": False, "reason": f"Invalid JSON: {exc.msg}"}
            if validation["valid"]:
                record.update({"decision": "MODEL_RESPONSE_CAPTURED", "mode": "api", "response": result, "artifact_validation": validation})
            else:
                record.update({"decision": "BLOCKED", "reason": "Worker failed the structured-deliverable contract.", "mode": "api", "response": result, "artifact_validation": validation})
        except (RuntimeError, urllib.error.URLError, urllib.error.HTTPError) as exc:
            record.update({"decision": "BLOCKED", "reason": error_text(exc)})
    output = EVIDENCE / f"{task.get('task_id', 'unknown')}-dispatch.json"
    write(output, record)
    print(json.dumps(record, indent=2))
    return 0 if record["decision"] in {"READY_FOR_MODEL_CALL", "MODEL_RESPONSE_CAPTURED"} else 1


def review(result_path: Path, allow_api: bool, provider: str) -> int:
    result = load(result_path)
    context = PROMPT.read_text(encoding="utf-8") + "\n\nRESULT TO REVIEW:\n" + json.dumps(result, indent=2)
    record = {"timestamp": now(), "source_result": str(result_path.resolve().relative_to(ROOT)), "live_trading": False}
    if not allow_api:
        record.update({"decision": "READY_FOR_REVIEW", "reason": "Dry run: reviewer was not called.", "mode": "dry_run"})
    else:
        try:
            response = call_anthropic(context) if provider == "anthropic" else call_openai(context)
            record.update({"decision": "REVIEW_CAPTURED", "mode": "api", "provider": provider, "response": response})
        except (RuntimeError, urllib.error.URLError, urllib.error.HTTPError) as exc:
            record.update({"decision": "BLOCKED", "reason": error_text(exc)})
    output = EVIDENCE / "review" / f"{result.get('task_id', 'unknown')}-review.json"
    write(output, record)
    print(json.dumps(record, indent=2))
    return 0 if record["decision"] in {"READY_FOR_REVIEW", "REVIEW_CAPTURED"} else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="TRILLZZ evidence-first controller")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    dispatch_parser = sub.add_parser("dispatch")
    dispatch_parser.add_argument("task", type=Path)
    dispatch_parser.add_argument("--allow-api", action="store_true", help="Consumes model API credits; never enables live trading.")
    review_parser = sub.add_parser("review")
    review_parser.add_argument("result", type=Path)
    review_parser.add_argument("--allow-api", action="store_true", help="Consumes model API credits; never enables live trading.")
    review_parser.add_argument("--provider", choices=("openai", "anthropic"), default="openai")
    args = parser.parse_args()
    if args.command == "status": return status()
    if args.command == "dispatch": return dispatch(args.task, args.allow_api)
    return review(args.result, args.allow_api, args.provider)

if __name__ == "__main__":
    raise SystemExit(main())
