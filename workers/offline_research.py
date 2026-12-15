"""Run reviewed development replays and record corrective decisions locally."""

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import research_engine
import aussie_china_pmi
import cot_positioning
import euro_ecb_conference
import euro_weekend_continuation
import holiday_liquidity
import stellar_lite_risk
import sterling_overshoot
import uk_wage_surprise
import yen_volatility_stress

ROOT = Path(__file__).resolve().parents[1]
ADAPTERS = {
    "one_bar_direction_v1", "four_bar_breakout_v1", "four_bar_mean_reversion_v1",
    "two_bar_reversal_v1", "inside_bar_break_v1", "four_bar_trend_v1",
    "engulfing_close_v1", "range_contraction_v1", "two_bar_momentum_v1",
    "previous_day_break_v1", "wick_rejection_v1", "two_bar_acceleration_v1",
}
SCHEDULED_ADAPTERS = {
    cot_positioning.ADAPTER: (cot_positioning, "AUDUSD", (2015, 2016)),
    uk_wage_surprise.ADAPTER: (uk_wage_surprise, "GBPUSD", uk_wage_surprise.YEARS),
    holiday_liquidity.ADAPTER: (holiday_liquidity, "GBPUSD", holiday_liquidity.YEARS),
}
ACCOUNT_ADAPTERS = {
    sterling_overshoot.ADAPTER: (sterling_overshoot, ("GBPUSD", "reversal", 14, 8, 25, None)),
    euro_weekend_continuation.ADAPTER: (euro_weekend_continuation, ("EURUSD", "continuation", 7, 16, 25, None)),
    euro_ecb_conference.ADAPTER: (euro_ecb_conference, ("EURUSD", "continuation", 15, 8, 25, None)),
    yen_volatility_stress.ADAPTER: (yen_volatility_stress, ("USDJPY", "continuation", 13, 16, 30, None)),
    aussie_china_pmi.ADAPTER: (aussie_china_pmi, ("AUDUSD", "continuation", 2, 16, 25, None)),
}
CORRECTIONS = {
    "DATA_COVERAGE": "Repair canonical coverage or cache an independently sourced replacement and update its provenance. Keep the rules and dates fixed.",
    "LOW_SAMPLE": "Check opportunity frequency before reading returns. Review a distinct mechanism or freeze additional development data before a separate investigation.",
    "NO_EDGE_AFTER_SPREAD": "Retire this rule. Require a genuinely different economic mechanism with enough plausible price movement to cover the spread.",
    "COST_SENSITIVITY": "Review one concrete turnover or execution change with equal or stricter modeled costs. Freeze it before replay.",
    "DRAWDOWN": "Review one concrete risk reduction with the same cost assumptions and drawdown limit. Freeze it before replay.",
    "CONTROL_UNDERPERFORMANCE": "Test whether the signal adds information beyond directional drift on separate development data before changing the rule.",
    "ACCOUNT_RISK_BREACH": "Review the recorded breach and its execution path before any further account replay.",
    "AFTER_COST_LOSS": "Keep this stopped rule research-only. Review the annual economics and the cost-adjusted stop exits.",
    "DEVELOPMENT_PASS": "Review for independent replay and evidence on separate data before taking any further step.",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, allow_nan=False).encode("utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def publish(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     delete=False) as stream:
        temp = Path(stream.name)
        try:
            json.dump(value, stream, indent=2, allow_nan=False)
            stream.write("\n")
        except BaseException:
            stream.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def identity(spec):
    hour_key = "entry_hour_local" if "entry_hour_local" in spec else "entry_hour_utc"
    return (
        spec["adapter"], spec["pair"], spec["direction"], spec[hour_key],
        spec.get("max_hold_bars", 1), spec.get("stop_pips"), spec.get("target_pips"),
    )


def validate(job, allowed_years):
    spec = job["spec"]
    if set(spec) - {"candidate_id", "adapter", "pair", "direction", "entry_hour_utc", "entry_hour_local",
                    "max_hold_bars", "stop_pips", "target_pips", "pip_size",
                    "commission_pips_round_trip", "slippage_pips_each_fill"}:
        raise ValueError("spec contains fields the replay does not support")
    adapter, pair, direction, hour, hold, stop, target = identity(spec)
    local_clock = adapter == euro_ecb_conference.ADAPTER
    if ("entry_hour_local" in spec) != local_clock or ("entry_hour_utc" in spec) == local_clock:
        raise ValueError("spec must use the registered entry clock")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", spec["candidate_id"]):
        raise ValueError("candidate_id must contain only letters, numbers, underscores or hyphens")
    account_adapter = ACCOUNT_ADAPTERS.get(adapter)
    if (adapter not in ADAPTERS and adapter not in SCHEDULED_ADAPTERS and not account_adapter
            or pair not in {"AUDUSD", "EURUSD", "GBPUSD", "USDJPY"}):
        raise ValueError("this runner supports registered M15 bar adapters and pairs")
    if direction not in {"continuation", "reversal"} or (
            adapter == "four_bar_mean_reversion_v1" and direction != "reversal"):
        raise ValueError("invalid adapter direction")
    holding_periods = (1, 4, 8, 16, 32) if adapter == cot_positioning.ADAPTER else (1, 4, 8, 16)
    if type(hour) is not int or not 0 <= hour < 24 or type(hold) is not int or hold not in holding_periods:
        raise ValueError("invalid entry hour or holding period")
    if any(v is not None and (type(v) not in (int, float) or not 0 < v <= 500)
           for v in (stop, target)):
        raise ValueError("invalid stop or target")
    if spec["pip_size"] != (0.01 if pair == "USDJPY" else 0.0001):
        raise ValueError("wrong pip size for pair")
    years = job["development_years"]
    if len(years) < 2 or sorted(set(years)) != years or not set(years) <= allowed_years:
        raise ValueError("use at least two ordered, distinct approved development years")
    if account_adapter:
        module, rules = account_adapter
        if (pair, direction, hour, hold, stop, target) != rules or tuple(years) != module.YEARS:
            raise ValueError("account test must use its frozen years, pair, signal, stop and exit")
        if getattr(module, "USES_SIGNAL_ARCHIVE", False) and not Path(job["signal_archive"]).is_absolute():
            raise ValueError("set the absolute path to the local signal archive")
        if getattr(module, "SIGNAL_FILES", ()):
            sources = job["signal_archives"]
            if set(sources) != set(module.SIGNAL_FILES) or any(
                not Path(source["path"]).is_absolute() or not re.fullmatch("[0-9a-f]{64}", source["sha256"])
                for source in sources.values()
            ):
                raise ValueError("supply all canonical signal file paths and their frozen hashes")
    if adapter in SCHEDULED_ADAPTERS:
        _, required_pair, required_years = SCHEDULED_ADAPTERS[adapter]
        required_direction = "reversal" if adapter == holiday_liquidity.ADAPTER else "continuation"
        if (pair != required_pair or direction != required_direction or tuple(years) != required_years
                or "max_hold_bars" not in spec or hour + hold / 4 >= 24
                or stop is not None or target is not None):
            raise ValueError("scheduled adapter requires its registered pair, years and fixed intraday exit")
        if adapter == uk_wage_surprise.ADAPTER and hour != 10:
            raise ValueError("UK wage rule must enter at 10:00 London time")
        if adapter == holiday_liquidity.ADAPTER and hour != 12:
            raise ValueError("holiday reversal must enter at 12:00 London time")
        if not Path(job["signal_archive"]).is_absolute():
            raise ValueError("set the absolute path to the local signal archive")
    if type(job["min_trades_per_year"]) is not int or job["min_trades_per_year"] < 1:
        raise ValueError("set a positive per-year trade minimum")
    commission = (job["commission_usd_per_standard_lot"] if adapter == yen_volatility_stress.ADAPTER
                  else spec["commission_pips_round_trip"])
    costs = (commission, spec["slippage_pips_each_fill"],
             job["stress_extra_slippage_each_fill"],
             job["max_drawdown_usd" if account_adapter else "max_drawdown_pips"])
    if any(type(v) not in (int, float) or not math.isfinite(v) or v < 0 for v in costs):
        raise ValueError("set finite nonnegative costs and drawdown limit")
    if costs[2] <= 0 or costs[3] <= 0:
        raise ValueError("set a positive stress increment and drawdown limit")
    if not isinstance(job["rationale"], str) or not job["rationale"].strip():
        raise ValueError("record the economic rationale before running")
    if not re.fullmatch(r"[A-Z0-9_-]{2,80}", job["mechanism_id"]):
        raise ValueError("record the shared mechanism ID or a stable local mechanism ID")


def known_rules(root):
    prior = {}
    for path in sorted((root / "queue/research-specs").glob("*.json")):
        spec = read(path)
        try:
            key = identity(spec)
        except KeyError:
            continue
        prior.setdefault(key, []).append(spec["candidate_id"])
    return prior


def reviewed_history(entries):
    history = []
    for entry in entries:
        path = Path(entry["artifact"])
        raw = path.read_bytes()
        if digest(raw) != entry["artifact_sha256"]:
            raise ValueError(f"reviewed result changed: {entry['candidate']}")
        result = json.loads(raw)
        if result["decision"] != entry["verdict"]:
            raise ValueError(f"reviewed verdict differs: {entry['candidate']}")
        history.append(entry)
    return history


def correction_decision(job, previous):
    correction = job.get("correction")
    if not correction:
        return False
    failure = previous["first_failure"]
    old = previous["job"]
    spec, old_spec = job["spec"], old["spec"]
    if correction.get("parent_receipt") != previous["receipt_id"] or correction.get("failure") != failure:
        return False
    if old.get("correction"):
        return False
    rationale = correction.get("evidence")
    if not isinstance(rationale, str) or not rationale.strip():
        return False
    if any(job[key] != old[key] for key in
           ("development_years", "min_trades_per_year", "max_drawdown_pips")):
        return False
    if any(spec[key] < old_spec[key] for key in
           ("commission_pips_round_trip", "slippage_pips_each_fill")):
        return False
    if job["stress_extra_slippage_each_fill"] < old["stress_extra_slippage_each_fill"]:
        return False
    current, former = identity(spec), identity(old_spec)
    if current[:4] != former[:4]:
        return False
    if failure == "COST_SENSITIVITY":
        return current[4] > former[4] and current[5:] == former[5:]
    if failure == "DRAWDOWN":
        smaller_stop = current[5] is not None and (former[5] is None or current[5] < former[5])
        return current[6] == former[6] and (
            (current[4] < former[4] and current[5] == former[5])
            or (current[4] == former[4] and smaller_stop))
    return False


def summarize(trades):
    equity = peak = drawdown = 0.0
    for trade in trades:
        for mark in trade.get("bar_open_liquidation_pips", []):
            peak = max(peak, equity + mark)
            drawdown = max(drawdown, peak - equity - mark)
        equity += trade["net_pips"]
        peak = max(peak, equity)
        drawdown = max(drawdown, peak - equity)
    return {
        "trades": len(trades), "net_pips": round(equity, 6),
        "max_drawdown_pips": round(drawdown, 6),
        "expectancy_pips": round(equity / len(trades), 6) if trades else None,
    }


def canonical_rows(raw_inputs):
    rows_by_year = {}
    for year, (data, proof) in raw_inputs.items():
        if not data or not proof or json.loads(proof).get("canonical_sha256") != digest(data):
            raise ValueError(f"{year} canonical prices are missing or their provenance hash differs")
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
        if not rows:
            raise ValueError(f"{year} canonical price file has no data rows")
        rows_by_year[year] = rows
    return rows_by_year


def replay(job, raw_inputs, signal_archive=None):
    spec = job["spec"]
    setups = {
        "spread_only": dict(spec, commission_pips_round_trip=0, slippage_pips_each_fill=0),
        "base": spec,
        "stress": dict(spec, slippage_pips_each_fill=spec["slippage_pips_each_fill"]
                       + job["stress_extra_slippage_each_fill"]),
    }
    rows_by_year = canonical_rows(raw_inputs)
    details = {}
    matched = {}
    if spec["adapter"] in SCHEDULED_ADAPTERS:
        adapter, _, _ = SCHEDULED_ADAPTERS[spec["adapter"]]
        signal_days = adapter.signals(signal_archive)
        ledgers = {}
        baseline_results = {}
        coverage = {}
        is_holiday = adapter == holiday_liquidity
        for year, rows in rows_by_year.items():
            if is_holiday:
                candidate, controls, matches, coverage[year] = holiday_liquidity.schedule(
                    rows, year, signal_days, spec["max_hold_bars"])
                ledgers[year], baselines, _ = cot_positioning.replay(rows, year, setups, candidate)
                control_ledger, _, _ = cot_positioning.replay(
                    rows, year, {"base": setups["stress"]}, controls, include_baselines=False)
                control_pips = {trade["entry_utc"][:10]: trade["net_pips"] for trade in control_ledger["base"]}
                pairs = []
                for trade in ledgers[year]["stress"]:
                    day = trade["entry_utc"][:10]
                    if day in matches:
                        dates = matches[day]
                        mean = sum(control_pips[date] for date in dates) / len(dates)
                        pairs.append({"date": day, "controls": dates,
                                      "uplift_pips": round(trade["net_pips"] - mean, 6)})
                matched[year] = {"pairs": pairs, "control_trades": control_ledger["base"],
                                 "stressed_uplift_pips": round(
                    sum(pair["uplift_pips"] for pair in pairs), 6)}
            else:
                ledgers[year], baselines, coverage[year] = cot_positioning.replay(rows, year, setups, signal_days)
            baseline_results[year] = {side: summarize(trades) for side, trades in baselines.items()}
        details = {"coverage": coverage, "stressed_same_date_directional_controls": baseline_results}
        if is_holiday:
            details["stressed_matched_ordinary_weekdays"] = matched
        coverage_floor = 0.9 if is_holiday else 0.95
        if any(row["complete"] < coverage_floor * row["signals"] or row.get("unmatched")
               for row in coverage.values()):
            return "DATA_COVERAGE", details
    else:
        ledgers = {
            year: {mode: research_engine.simulate(rows, rules) for mode, rules in setups.items()}
            for year, rows in rows_by_year.items()
        }
    blocks = {year: {mode: summarize(trades) for mode, trades in variants.items()}
              for year, variants in ledgers.items()}
    pooled = {mode: summarize([trade for block in ledgers.values() for trade in block[mode]])
              for mode in setups}
    if any(block["stress"]["trades"] < job["min_trades_per_year"] for block in blocks.values()):
        decision = "LOW_SAMPLE"
    elif any(block["spread_only"]["net_pips"] <= 0 for block in blocks.values()):
        decision = "NO_EDGE_AFTER_SPREAD"
    elif any(block[mode]["net_pips"] <= 0 for block in blocks.values() for mode in ("base", "stress")):
        decision = "COST_SENSITIVITY"
    elif pooled["stress"]["max_drawdown_pips"] > job["max_drawdown_pips"]:
        decision = "DRAWDOWN"
    elif details and any(blocks[year]["stress"]["net_pips"] <= max(
            control["net_pips"] for control in controls.values())
            for year, controls in baseline_results.items()):
        decision = "CONTROL_UNDERPERFORMANCE"
    elif matched and any(item["stressed_uplift_pips"] <= 0 for item in matched.values()):
        decision = "CONTROL_UNDERPERFORMANCE"
    else:
        decision = "DEVELOPMENT_PASS"
    return decision, {"blocks": blocks, "pooled": pooled, "ledgers": ledgers, **details}


def run_job(job, root, evidence, prior, closed, grant=None):
    spec = job["spec"]
    cid = spec["candidate_id"]
    key = identity(spec)
    stored = sorted(evidence.glob("*/receipt.json"))
    receipts = [read(path) for path in stored]
    matching = [rec for rec in receipts if rec["job"]["spec"]["candidate_id"] == cid]
    job_hash = digest(encoded(job))
    if any(rec["job_sha256"] != job_hash for rec in matching):
        return {"candidate_id": cid, "decision": "FROZEN_JOB_CHANGED"}
    if key in prior:
        return {"candidate_id": cid, "decision": "ALREADY_REGISTERED",
                "previous_candidates": prior[key]}
    if job["mechanism_id"] in closed:
        return {"candidate_id": cid, "decision": "CLOSED_MECHANISM",
                "reason": closed[job["mechanism_id"]]}
    others = [rec for rec in receipts if rec not in matching and (
        identity(rec["job"]["spec"])[:3] == key[:3]
        or rec["job"]["mechanism_id"] == job["mechanism_id"])]
    exact = [rec for rec in others if identity(rec["job"]["spec"]) == key]
    if exact:
        return {"candidate_id": cid, "decision": "ALREADY_REGISTERED",
                "previous_receipt": exact[-1]["receipt_id"]}
    final = next((rec for rec in matching if rec["first_failure"] != "DATA_COVERAGE"), None)
    if final:
        receipt = final
        if grant is not None and any(receipt.get(k) != grant[k] for k in ("runner_sha256", "engine_sha256")):
            return {"candidate_id": cid, "decision": "INCOMPATIBLE_RECEIPT_ENGINE"}
        if grant is not None and receipt.get("input_sha256") != grant["files"]:
            return {"candidate_id": cid, "decision": "INCOMPATIBLE_RECEIPT_INPUT"}
        return {"candidate_id": cid, "decision": "CACHED", "receipt": receipt["receipt_id"],
                "first_failure": receipt["first_failure"]}
    if not matching:
        related = sorted({cid for rules, ids in prior.items() if rules[:3] == key[:3] for cid in ids})
        correction = job.get("correction", {})
        parent_id = correction.get("parent_receipt")
        if parent_id and any(rec["job"].get("correction", {}).get("parent_receipt") == parent_id
                             for rec in receipts):
            return {"candidate_id": cid, "decision": "CORRECTION_ALREADY_USED"}
        if (related or others or correction) and not any(correction_decision(job, rec) for rec in others):
            return {"candidate_id": cid, "decision": "REVIEW_RELATED_RULE",
                    "previous_candidates": related, "previous_receipts": [rec["receipt_id"] for rec in others]}

    def get_bytes(path):
        return path.read_bytes() if path.is_file() else None

    def read_pair(pair):
        return {year: (
            get_bytes(root / "data/evtradelabs/canonical" / f"{pair}_{year}_M15.csv"),
            get_bytes(root / "evidence/ev-canonical" / f"{pair}_{year}.json"),
        ) for year in job["development_years"]}

    def fingerprints(raw):
        return {str(year): [digest(data) if data is not None else None for data in files]
                for year, files in raw.items()}

    raw_inputs = read_pair(spec["pair"])
    inputs = fingerprints(raw_inputs)
    if grant is not None:
        if inputs != grant["files"]:
            return {"candidate_id": cid, "decision": "APPROVED_INPUT_CHANGED"}
        scoped_rows = canonical_rows(raw_inputs)
        actual_dates = {str(year): sorted({row["timestamp_utc"][:10] for row in rows})
                        for year, rows in scoped_rows.items()}
        if actual_dates != grant["approved_utc_dates"]:
            return {"candidate_id": cid, "decision": "DATE_SCOPE_MISMATCH"}
        allocation = evidence / "tradez-allocations" / (grant["trial_id"] + ".json")
        binding = {"candidate_id": cid, "job_sha256": job_hash, "input_sha256": inputs,
                   "authority_ref": grant["authority_ref"]}
        if allocation.exists():
            if read(allocation) != binding:
                return {"candidate_id": cid, "decision": "ALLOCATION_ALREADY_USED"}
        else:
            publish(allocation, binding)
    signal_archive = None
    scheduled = SCHEDULED_ADAPTERS.get(spec["adapter"])
    account_adapter = ACCOUNT_ADAPTERS.get(spec["adapter"])
    account_module = account_adapter[0] if account_adapter else None
    uses_archive = getattr(account_module, "USES_SIGNAL_ARCHIVE", False)
    signal_files = getattr(account_module, "SIGNAL_FILES", ())
    extra_replay_args = {}
    if scheduled or uses_archive:
        signal_archive = get_bytes(Path(job["signal_archive"]))
        inputs["signal_archive"] = digest(signal_archive) if signal_archive is not None else None
    if uses_archive:
        extra_replay_args["signal_archive"] = signal_archive
    if signal_files:
        archives = {}
        inputs["signal_archives"] = {}
        for name in signal_files:
            source = job["signal_archives"][name]
            data = get_bytes(Path(source["path"]))
            actual = digest(data) if data is not None else None
            inputs["signal_archives"][name] = actual
            archives[name] = data if actual == source["sha256"] else None
        extra_replay_args["signal_archives"] = archives
    if account_adapter:
        runtime = read(root / "config/autopilot.json")
        if any(runtime[key] for key in ("live_trading", "broker_access", "demo_orders")):
            raise ValueError("account replay requires the offline runtime flags")
        raw_peers = {pair: read_pair(pair) for pair in account_module.PEERS}
        profile_raw = (root / "config/generic-risk-profile.json").read_bytes()
        inputs["peer_prices"] = {pair: fingerprints(raw) for pair, raw in raw_peers.items()}
        inputs["risk_profile_sha256"] = digest(profile_raw)
    # Input changes permit retries of data blockers. Outcome changes require a new reviewed job.
    receipt_id = digest(encoded({"job_sha256": job_hash, "input_sha256": inputs}))
    path = evidence / receipt_id / "receipt.json"
    if path.is_file():
        cached = read(path)
        if grant is not None and any(cached.get(k) != grant[k] for k in ("runner_sha256", "engine_sha256")):
            return {"candidate_id": cid, "decision": "INCOMPATIBLE_RECEIPT_ENGINE"}
        return {"candidate_id": cid, "decision": "CACHED", "receipt": receipt_id,
                "first_failure": cached["first_failure"]}
    try:
        if account_adapter:
            decision, result = account_module.replay(
                job, canonical_rows(raw_inputs), {pair: canonical_rows(raw) for pair, raw in raw_peers.items()},
                json.loads(profile_raw)["fundednext_profile"], **extra_replay_args)
        else:
            decision, result = replay(job, raw_inputs, signal_archive)
    except (KeyError, UnicodeError, ValueError) as error:
        decision, result = "DATA_COVERAGE", {"data_error": str(error)}
    receipt = {
        "receipt_id": receipt_id, "job": job, "job_sha256": job_hash, "input_sha256": inputs,
        "engine_sha256": digest(Path(
            cot_positioning.tick_execution.__file__ if scheduled else research_engine.__file__).read_bytes()),
        "runner_sha256": digest(Path(__file__).read_bytes()),
        "first_failure": decision, "next_action": CORRECTIONS[decision], "result": result,
        "promotion": "NO_GO", "scope": "Reused development M15 bars and modeled costs.",
    }
    if account_adapter:
        receipt["engine_sha256"] = digest(Path(sterling_overshoot.__file__).read_bytes())
        receipt["signal_adapter_sha256"] = digest(Path(account_module.__file__).read_bytes())
        receipt["risk_policy_sha256"] = digest(Path(stellar_lite_risk.__file__).read_bytes())
        receipt["scope"] += " One position; phase 1 and funded account simulations. M15 extrema approximate intrabar exposure."
        if account_module == euro_ecb_conference:
            receipt["scope"] += " Concurrent US news may also move EUR/USD in the conference window."
        elif account_module == yen_volatility_stress:
            receipt["scope"] += " Archived volatility values are latest-vintage, not independently verified point-in-time vintages. USD conversion uses recorded bid/ask or conservative bar bounds."
        elif account_module == aussie_china_pmi:
            receipt["scope"] += " China PMI actuals and forecasts come from a retrospective calendar. Pre-release forecast vintages are unverified."
    if scheduled:
        adapter, _, _ = scheduled
        receipt["signal_adapter_sha256"] = digest(Path(adapter.__file__).read_bytes())
        receipt["scheduled_replay_sha256"] = digest(Path(cot_positioning.__file__).read_bytes())
        receipt["scope"] += " Drawdown is marked at bar opens."
        if adapter == cot_positioning:
            receipt["scope"] += " CFTC historical snapshots use a seven-day lag; release vintages are unverified."
        elif adapter == uk_wage_surprise:
            receipt["scope"] += " The economic calendar is retrospective. Pre-release consensus vintages are unverified."
        else:
            receipt["scope"] += " Closure dates come from a retrospective bank holiday calendar."
    publish(path, receipt)
    return {"candidate_id": cid, "decision": decision, "receipt": receipt_id,
            "next_action": receipt["next_action"]}


def run(plan, root=ROOT, grants=None):
    allowed_years = set(plan["approved_development_years"])
    yen_development_years = set(plan.get("approved_yen_volatility_development_years", []))
    if not yen_development_years <= set(yen_volatility_stress.YEARS):
        raise ValueError("USD/JPY volatility replay can only use its approved, reused development years")
    if not allowed_years or not allowed_years <= set(range(2015, 2021)):
        raise ValueError("approved development years must come from the kit's 2015–2020 research data")
    registry = Path(plan["do_not_retest_csv"])
    if not registry.is_absolute():
        registry = root / registry
    with registry.open(newline="", encoding="utf-8-sig") as stream:
        closed = {row["master_mechanism_id"]: row["overall_verdict"] for row in csv.DictReader(stream)}
    if not closed:
        raise ValueError("shared rejection registry is empty")
    previous = known_rules(root)
    history = reviewed_history(plan.get("reviewed_history", []))
    evidence = root / "evidence/offline-research"
    actions = []
    ids = set()
    for job in plan["jobs"]:
        job_years = (yen_development_years if job["spec"]["adapter"] == yen_volatility_stress.ADAPTER
                     else allowed_years)
        validate(job, job_years)
        cid = job["spec"]["candidate_id"]
        if cid in ids:
            raise ValueError(f"duplicate candidate ID in plan: {cid}")
        ids.add(cid)
    evidence.mkdir(parents=True, exist_ok=True)
    retired = plan.get("retired_candidates", {})
    if set(retired) - ids:
        raise ValueError("retirement references an unknown candidate")
    with closing(sqlite3.connect(evidence / "run-lock.sqlite3", timeout=30)) as lock:
        lock.execute("BEGIN IMMEDIATE")
        for job in plan["jobs"]:
            cid = job["spec"]["candidate_id"]
            if cid in retired:
                actions.append(dict(retired[cid], candidate_id=cid, decision="RETIRED"))
            else:
                actions.append(run_job(job, root, evidence, previous, closed, (grants or {}).get(cid)))
        summary = {
            "mode": "OFFLINE_RESEARCH_ONLY", "model_calls": 0,
            "previous_rule_count": len(previous), "closed_mechanism_count": len(closed),
            "reviewed_history": history, "actions": actions,
        }
        publish(evidence / "last-run.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=ROOT / "config/offline-research.json")
    args = parser.parse_args()
    print(json.dumps(run(read(args.plan)), indent=2))
