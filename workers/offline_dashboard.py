from datetime import datetime, timezone
import hashlib
import json
import re

OUTCOMES = {"LOW_SAMPLE", "NO_EDGE_AFTER_SPREAD", "COST_SENSITIVITY", "DRAWDOWN",
            "CONTROL_UNDERPERFORMANCE", "ACCOUNT_RISK_BREACH", "AFTER_COST_LOSS", "DEVELOPMENT_PASS"}
STATES = {"NO_INBOX", "EMPTY", "QUEUE_CHECKED", "FAILED"}

def as_map(value):
    return value if isinstance(value, dict) else {}

def offline_status(root, heartbeat, now=None):
    current = now or datetime.now(timezone.utc)
    stamp = heartbeat.get("timestamp")
    recent = False
    age = None
    try:
        when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        age = (current - when).total_seconds()
        recent = 0 <= age <= 900
        stamp = when.astimezone(timezone.utc).isoformat()
    except (AttributeError, TypeError, ValueError):
        stamp = None
    handoff = as_map(heartbeat.get("offline_handoff"))
    state = handoff.get("status")
    if not isinstance(state, str) or state not in STATES:
        state = "CHECKING" if heartbeat.get("status") == "offline_handoff_running" else "UNOBSERVED"
    counts = dict(entries=0, verified_receipts=0, cached=0, blocked=0, completed_backtests=0, zero_trade_replays=0)
    actions = handoff.get("actions")
    seen = set()
    for raw in (actions if isinstance(actions, list) else []):
        item = as_map(raw)
        counts["entries"] += 1
        ident = item.get("receipt")
        decision = item.get("decision")
        try:
            if not isinstance(ident, str) or not re.fullmatch(r"[a-f0-9]{64}", ident):
                raise ValueError("missing receipt")
            path = root / "evidence" / "offline-research" / ident / "receipt.json"
            receipt = as_map(json.loads(path.read_text(encoding="utf-8")))
            candidate = as_map(as_map(receipt.get("job")).get("spec")).get("candidate_id")
            identity = {"job_sha256": receipt["job_sha256"], "input_sha256": receipt["input_sha256"]}
            expected = hashlib.sha256(json.dumps(identity, sort_keys=True, allow_nan=False).encode()).hexdigest()
            if candidate != item.get("candidate_id") or not candidate or expected != ident or receipt.get("receipt_id") != ident:
                raise ValueError("receipt mismatch")
            if decision == "CACHED":
                counts["cached"] += 1
                if ident not in seen:
                    counts["verified_receipts"] += 1
                    seen.add(ident)
                continue
            if ident in seen or not isinstance(decision, str) or receipt.get("first_failure") != decision or decision not in OUTCOMES:
                raise ValueError("not a new verified replay")
            result = as_map(receipt.get("result"))
            pooled = as_map(result.get("pooled"))
            numbers = [as_map(v).get("trades") for v in pooled.values()]
            if not numbers or any(type(n) is not int or n < 0 for n in numbers):
                raise ValueError("trade counts unavailable")
            counts["verified_receipts"] += 1
            seen.add(ident)
            counts["completed_backtests" if any(numbers) else "zero_trade_replays"] += 1
        except (OSError, TypeError, ValueError, KeyError):
            counts["blocked"] += 1
    return {"status": state, "global_dispatch_enabled": heartbeat.get("enabled") is True,
            "heartbeat_at": stamp, "heartbeat_fresh": recent, "counts": counts}
