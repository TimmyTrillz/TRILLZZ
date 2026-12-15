"""Offline-only admission gate for the existing deterministic backtest runner."""
import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import date
from pathlib import Path
import offline_research as runner

ROOT = Path(__file__).resolve().parents[1]
FORMAT = "TRADEZ_OFFLINE_V1"
HANDOFF_DEVELOPMENT_YEARS = frozenset({2018, 2019, 2020})
NO_PRICE_DECISIONS = {
    "REVIEW_RELATED_RULE", "ALREADY_REGISTERED",
    "CLOSED_MECHANISM", "FROZEN_JOB_CHANGED", "CORRECTION_ALREADY_USED",
    "INCOMPATIBLE_RECEIPT_ENGINE", "INCOMPATIBLE_RECEIPT_INPUT",
    "ALLOCATION_ALREADY_USED", "CACHE_BINDING_CONFLICT",
}

def hash_file(path):
    return runner.digest(path.read_bytes())

def attempt_barrier(path, cid, grant, no_start=None):
    """Durably mark intent; an interrupted attempt is sticky."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=5, isolation_level=None)) as db:
        if db.execute("PRAGMA journal_mode=DELETE").fetchone()[0].lower() != "delete":
            raise RuntimeError("attempt journal mode is not rollback journal")
        db.execute("PRAGMA synchronous=EXTRA")
        if db.execute("PRAGMA synchronous").fetchone()[0] != 3:
            raise RuntimeError("attempt journal durability not confirmed")
        db.execute("CREATE TABLE IF NOT EXISTS attempts ("
                   "trial TEXT COLLATE NOCASE PRIMARY KEY NOT NULL,"
                   "job_digest TEXT UNIQUE NOT NULL, grant_digest TEXT NOT NULL,"
                   "candidate TEXT NOT NULL, disposition TEXT NOT NULL)")
        db.execute("BEGIN IMMEDIATE")
        trial, job_hash = grant["trial_id"], grant["job_sha256"]
        key = (trial, job_hash, runner.digest(runner.encoded(grant)), cid)
        try:
            rows = db.execute(
                "SELECT trial,job_digest,grant_digest,candidate,disposition FROM attempts "
                "WHERE trial=? OR job_digest=?", (trial, job_hash)
            ).fetchall()
            if not rows and no_start is None:
                db.execute("INSERT INTO attempts VALUES(?,?,?,?,?)", (*key, "INTENT"))
                verdict = "NEW"
            elif len(rows) == 1 and tuple(rows[0][:4]) == key:
                if no_start is not None:
                    if no_start not in NO_PRICE_DECISIONS or rows[0][4] != "INTENT":
                        raise RuntimeError("not an authorised no-start reconciliation")
                    db.execute("UPDATE attempts SET disposition=? WHERE trial=?", (no_start, trial))
                    verdict = no_start
                elif rows[0][4] in NO_PRICE_DECISIONS:
                    verdict = rows[0][4]
                else:
                    verdict = "PRIOR_INTENT"
            else:
                verdict = "BINDING_CONFLICT"
            db.execute("COMMIT")  # outcome code is unreachable unless commit succeeds
            return verdict
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise


def candidate_id(job):
    if not isinstance(job, dict) or not isinstance(job.get("spec"), dict):
        return None
    cid = job["spec"].get("candidate_id")
    return cid if isinstance(cid, str) and cid.strip() else None


def verify_cached(job, grant, action, receipt, evidence):
    """Never attribute a cached result to a different allocation."""
    result_id = action.get("receipt")
    if not isinstance(result_id, str) or not re.fullmatch(r"[0-9a-f]{64}", result_id):
        return False
    expected_id = runner.digest(runner.encoded({
        "job_sha256": grant["job_sha256"], "input_sha256": grant["files"]
    }))
    if result_id != expected_id:
        return False
    binding = {
        "candidate_id": candidate_id(job), "job_sha256": grant["job_sha256"],
        "input_sha256": grant["files"], "authority_ref": grant["authority_ref"],
    }
    try:
        if runner.read(receipt) != binding:
            return False
        terminal = runner.read(evidence / result_id / "receipt.json")
        return (
            terminal["receipt_id"] == result_id and terminal["job"] == job
            and terminal["job_sha256"] == grant["job_sha256"]
            and terminal["input_sha256"] == grant["files"]
            and terminal["first_failure"] == action["first_failure"]
            and terminal["runner_sha256"] == grant["runner_sha256"]
            and terminal["engine_sha256"] == grant["engine_sha256"]
        )
    except (KeyError, OSError, TypeError, ValueError):
        return False


def run(root=ROOT):
    config = root / "config"
    manifest = config / "tradez-offline-inbox.json"
    result = {"mode": "HANDOFF_ONLY", "status": "NO_INBOX", "model_calls": 0, "actions": []}
    if not manifest.is_file():
        return result
    m = runner.read(manifest)
    if (not isinstance(m, dict) or set(m) != {"format", "jobs"} or m["format"] != FORMAT
            or not isinstance(m["jobs"], list) or len(m["jobs"]) > 3):
        raise ValueError("invalid handoff queue (maximum three jobs)")
    if not m["jobs"]:
        result["status"] = "EMPTY"
        return result
    settings = runner.read(config / "autopilot.json")
    if any(settings.get(k) is not False for k in ("enabled", "live_trading", "broker_access", "demo_orders")):
        raise ValueError("research-only switches must all be off")
    authority = runner.read(config / "tradez-offline-approvals.json")
    if (not isinstance(authority, dict) or set(authority) != {"format", "grants"}
            or authority["format"] != FORMAT or not isinstance(authority["grants"], dict)):
        raise ValueError("invalid independent approval ledger")
    grants = authority["grants"]
    reserved = set()
    authority_ids = set()
    for authorized_cid, recorded in grants.items():
        normalized = authorized_cid.casefold() if isinstance(authorized_cid, str) else ""
        if not normalized.strip() or normalized in authority_ids:
            raise ValueError("ambiguous candidate namespace in independent approval ledger")
        authority_ids.add(normalized)
        trial = recorded.get("trial_id") if isinstance(recorded, dict) else None
        if not isinstance(trial, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", trial):
            raise ValueError("invalid trial namespace in independent approval ledger")
        if trial.casefold() in reserved:
            raise ValueError("trial allocation must be unique in the approval ledger")
        reserved.add(trial.casefold())
    legacy = runner.read(config / "offline-research.json")
    legacy_ids = {j["spec"]["candidate_id"].casefold() for j in legacy["jobs"]}
    registry = Path(legacy["do_not_retest_csv"])
    if not registry.is_absolute():
        registry = root / registry
    evidence = root / "evidence" / "offline-research"
    queued = Counter(cid.casefold() for cid in map(candidate_id, m["jobs"]) if cid is not None)
    for index, job in enumerate(m["jobs"]):
        cid = candidate_id(job)
        try:
            if cid is None:
                raise ValueError("invalid job or missing candidate id")
            if queued[cid.casefold()] != 1 or cid.casefold() in legacy_ids:
                raise ValueError("duplicate or legacy candidate")
            grant = grants[cid]
            validate_grant(job, grant, root, registry)
            plan = {
                "approved_development_years": job["development_years"],
                "do_not_retest_csv": str(registry),
                "jobs": [job],
            }
            receipt = evidence / "tradez-allocations" / (grant["trial_id"] + ".json")
        except (KeyError, OSError, TypeError, ValueError) as error:
            result["actions"].append({"candidate_id": cid, "queue_index": index,
                                      "decision": "BLOCKED", "reason": str(error)})
            continue

        # Execution has crossed the handoff boundary. An exception cannot tell us
        # whether budget was reserved or prices were inspected. Stop the batch.
        if runner.read(config / "tradez-offline-approvals.json") != authority:
            raise ValueError("independent approval ledger changed during this batch")
        try:
            # An existing allocation plus a missing/broken terminal receipt
            # can be a prior interrupted attempt. Never reprice it on a poll.
            try:
                prior_binding = runner.read(receipt)
            except FileNotFoundError:
                prior_binding = None
            else:
                if not isinstance(prior_binding, dict):
                    raise RuntimeError("existing allocation has malformed binding")
                expected_binding = {
                    "candidate_id": cid, "job_sha256": grant["job_sha256"],
                    "input_sha256": grant["files"], "authority_ref": grant["authority_ref"],
                }
                if prior_binding != expected_binding:
                    result["actions"].append({"candidate_id": cid,
                                               "decision": "ALLOCATION_ALREADY_USED"})
                    continue
                result_id = runner.digest(runner.encoded({
                    "job_sha256": grant["job_sha256"], "input_sha256": grant["files"]
                }))
                terminal = runner.read(evidence / result_id / "receipt.json")
                cached = {"candidate_id": cid, "decision": "CACHED", "receipt": result_id,
                          "first_failure": terminal["first_failure"]}
                if not verify_cached(job, grant, cached, receipt, evidence):
                    raise RuntimeError("previous allocation lacks a matching terminal receipt")
                result["actions"].append(cached)
                continue
            journal = evidence / "tradez-attempts.sqlite3"
            permit = attempt_barrier(journal, cid, grant)
            if permit in NO_PRICE_DECISIONS:
                result["actions"].append({
                    "candidate_id": cid, "decision": permit, "verified_prior_no_start": True
                })
                continue
            if permit != "NEW":
                raise RuntimeError("previous attempt is unresolved or authorization conflicts")
            actions = runner.run(plan, root, grants={cid: grant})["actions"]
            if (not isinstance(actions, list) or len(actions) != 1
                    or actions[0].get("candidate_id") != cid
                    or not isinstance(actions[0].get("decision"), str)):
                raise RuntimeError("execution returned an invalid or mismatched action")
            action = actions[0]
            if action["decision"] == "CACHED":
                if not verify_cached(job, grant, action, receipt, evidence):
                    action = {"candidate_id": cid, "decision": "CACHE_BINDING_CONFLICT",
                              "reason": "stored result does not prove this exact allocation"}
            if not receipt.is_file():
                if action["decision"] not in NO_PRICE_DECISIONS:
                    raise RuntimeError("execution missing allocation receipt")
                if attempt_barrier(journal, cid, grant, no_start=action["decision"]) != action["decision"]:
                    raise RuntimeError("no-start receipt could not be reconciled to the attempt")
        except Exception as error:
            result["status"] = "EXECUTION_UNCONFIRMED"
            result["actions"].append({
                "candidate_id": cid, "queue_index": index, "decision": "EXECUTION_UNCONFIRMED",
                "error_class": type(error).__name__,
                "reason": "reconcile the allocation and terminal receipt before retry",
            })
            result["remaining_unchecked"] = len(m["jobs"]) - index - 1
            return result
        result["actions"].append(action)
    result["status"] = "QUEUE_CHECKED"
    return result

def validate_grant(job, grant, root, registry):
    # Do not rely on the legacy runner's wider policy. Check the documented
    # handoff years without touching source data or writing attempt intent.
    years = job.get("development_years")
    if (not isinstance(years, list) or not years
            or any(type(year) is not int or year not in HANDOFF_DEVELOPMENT_YEARS
                   for year in years)
            or len(set(years)) != len(years)):
        raise ValueError("handoff requires distinct integer development years in 2018-2020")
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
    runner.validate(job, HANDOFF_DEVELOPMENT_YEARS)

if __name__ == "__main__":
    print(json.dumps(run(), allow_nan=False))
