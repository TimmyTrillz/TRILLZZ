"""Offline-only admission gate for the existing deterministic backtest runner."""
import json
import re
from datetime import date
from pathlib import Path
import offline_research as runner

ROOT = Path(__file__).resolve().parents[1]
FORMAT = "TRADEZ_OFFLINE_V1"

def hash_file(path):
    return runner.digest(path.read_bytes())

def run(root=ROOT):
    config = root / "config"
    manifest = config / "tradez-offline-inbox.json"
    result = {"mode": "HANDOFF_ONLY", "status": "NO_INBOX", "model_calls": 0, "actions": []}
    if not manifest.is_file():
        return result
    m = runner.read(manifest)
    if set(m) != {"format", "jobs"} or m["format"] != FORMAT or not isinstance(m["jobs"], list) or len(m["jobs"]) > 3:
        raise ValueError("invalid handoff queue (maximum three jobs)")
    if not m["jobs"]:
        result["status"] = "EMPTY"
        return result
    settings = runner.read(config / "autopilot.json")
    if any(settings.get(k) is not False for k in ("enabled", "live_trading", "broker_access", "demo_orders")):
        raise ValueError("research-only switches must all be off")
    authority = runner.read(config / "tradez-offline-approvals.json")
    if set(authority) != {"format", "grants"} or authority["format"] != FORMAT or not isinstance(authority["grants"], dict):
        raise ValueError("invalid independent approval ledger")
    legacy = runner.read(config / "offline-research.json")
    legacy_ids = {j["spec"]["candidate_id"] for j in legacy["jobs"]}
    registry = Path(legacy["do_not_retest_csv"])
    if not registry.is_absolute():
        registry = root / registry
    evidence = root / "evidence" / "offline-research"
    ids = set()
    trials = set()
    for job in m["jobs"]:
        if not isinstance(job, dict):
            raise ValueError("invalid job")
        spec = job["spec"]
        cid = spec["candidate_id"]
        if cid in ids or cid in legacy_ids:
            raise ValueError("duplicate or legacy candidate")
        ids.add(cid)
        try:
            grant = authority["grants"][cid]
            validate_grant(job, grant, root, registry)
            if grant["trial_id"] in trials:
                raise ValueError("trial budget repeated in same batch")
            trials.add(grant["trial_id"])
            plan = {
                "approved_development_years": job["development_years"],
                "do_not_retest_csv": str(registry),
                "jobs": [job],
            }
            def invoke():
                return runner.run(plan, root, grants={cid: grant})
            receipt = evidence / "tradez-allocations" / (grant["trial_id"] + ".json")
            action = invoke()["actions"][0]
            if not receipt.is_file() and action["decision"] not in {
                "APPROVED_INPUT_CHANGED", "REVIEW_RELATED_RULE", "ALREADY_REGISTERED",
                "CLOSED_MECHANISM", "FROZEN_JOB_CHANGED", "CORRECTION_ALREADY_USED",
                "INCOMPATIBLE_RECEIPT_ENGINE", "INCOMPATIBLE_RECEIPT_INPUT", "ALLOCATION_ALREADY_USED",
                "DATE_SCOPE_MISMATCH"
            }:
                raise RuntimeError("execution missing allocation receipt")
        except (KeyError, OSError, TypeError, ValueError) as error:
            action = {"candidate_id": cid, "decision": "BLOCKED", "reason": str(error)}
        result["actions"].append(action)
    result["status"] = "QUEUE_CHECKED"
    return result

def validate_grant(job, grant, root, registry):
    cid = job["spec"]["candidate_id"]
    required = {"trial_id", "authority_ref", "job_sha256", "scope", "files", "approved_utc_dates", "registry_sha256", "runner_sha256", "engine_sha256"}
    if set(grant) != required or grant["scope"] != "EXACT_FULL_FILE_DEVELOPMENT":
        raise ValueError("no full-file development authorization")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", grant["trial_id"]) or not str(grant["authority_ref"]).strip():
        raise ValueError("missing approved allocation reference")
    if sum(g.get("trial_id") == grant["trial_id"] for g in runner.read(root / "config/tradez-offline-approvals.json")["grants"].values()) != 1:
        raise ValueError("trial allocation must be unique in the approval ledger")
    if grant["job_sha256"] != runner.digest(runner.encoded(job)):
        raise ValueError(f"frozen job changed for {cid}")
    if job["spec"]["adapter"] not in runner.ADAPTERS:
        raise ValueError("handoff does not admit adapters with external inputs")
    if grant["runner_sha256"] != hash_file(root / "workers/offline_research.py") or grant["engine_sha256"] != hash_file(root / "workers/research_engine.py"):
        raise ValueError("runner or engine changed after approval")
    if grant["registry_sha256"] != hash_file(registry):
        raise ValueError("research exclusion registry changed after approval")
    if set(grant["files"]) != set(map(str, job["development_years"])) or any(
        not isinstance(h, list) or len(h) != 2 or not all(re.fullmatch(r"[0-9a-f]{64}", i) for i in h)
        for h in grant["files"].values()
    ):
        raise ValueError("missing exact canonical and provenance hashes")
    dates = grant["approved_utc_dates"]
    if set(dates) != set(grant["files"]) or any(not isinstance(v, list) or not v or sorted(set(v)) != v
                or any(str(date.fromisoformat(d).year) != y for d in v) for y, v in dates.items()):
        raise ValueError("missing explicit approved UTC date scope")
    runner.validate(job, set(range(2015, 2021)))

if __name__ == "__main__":
    print(json.dumps(run(), allow_nan=False))
