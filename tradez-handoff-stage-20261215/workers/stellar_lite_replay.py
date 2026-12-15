"""Run the $5k Stellar Lite offline account-risk replay and history audit."""

import hashlib
from pathlib import Path

from offline_research import publish, read
from stellar_lite_risk import D, Exposure, Order, StellarLiteRisk, ZERO

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config/generic-risk-profile.json"
EVIDENCE = ROOT / "evidence/offline-research"
START = "2026-11-02T09:00:00Z"
LATER = "2026-11-02T10:00:00Z"
TOMORROW = "2026-11-03T09:00:00Z"


def exposure(risk, notional=1000, floating=0, remaining=None, adverse=None):
    return Exposure(D(notional), D(floating), D(risk if remaining is None else remaining),
                    D(risk), D(risk), D(max(0, -floating) if adverse is None else adverse))


def check_scenarios(profile):
    result = {}

    def account(stage="phase1", days=None):
        return StellarLiteRisk(profile, stage, days)

    def allow(policy, amounts, expected_risk):
        decision = policy.pre_order(amounts)
        if decision["decision"] != "ALLOW" or D(decision["stressed_stop_loss_usd"]) != D(expected_risk):
            raise AssertionError(decision)
        return decision

    def reject(policy, order, reason):
        decision = policy.pre_order(order)
        if decision.get("reason") != reason:
            raise AssertionError(decision)
        return decision

    def breaches(snapshot, expected_firm=(), expected_risk=()):
        if (set(snapshot["firm_loss_limit_breaches"]) != set(expected_firm) or
                set(snapshot["funded_risk_proxy_flags"]) != set(expected_risk)):
            raise AssertionError(snapshot)
        return snapshot

    order = Order(D(100000), D(2500), True)
    granular = Order(D(100000), D(1000), True)

    policy = account()
    first = breaches(policy.observe(START, 5000))
    first_order = allow(policy, order, 50)
    second = breaches(policy.observe(START, 5000, pending=[exposure(50, 2000)]))
    second_order = allow(policy, order, 25)
    policy.observe(START, 5000, pending=[exposure(50, 2000), exposure(25)])
    third_order = reject(policy, order, "minimum_lot_exceeds_headroom")
    result["pending_orders_reserve_daily_and_aggregate_risk"] = {
        "snapshots": [first, second], "decisions": [first_order, second_order, third_order]}

    policy = account()
    cap = breaches(policy.observe(START, 5000, pending=[exposure(10)] * 3))
    count_block = reject(policy, granular, "position_count")
    notional = breaches(policy.observe(LATER, 5000, pending=[exposure(10, 4500)]))
    notional_block = reject(policy, granular, "minimum_lot_exceeds_headroom")
    result["three_positions_and_gross_notional"] = {"snapshots": [cap, notional],
                                                   "decisions": [count_block, notional_block]}

    policy = account()
    policy.observe(START, 5000)
    partial = breaches(policy.observe(LATER, 4940, [exposure(25, floating=-10, remaining=12)]))
    sized = allow(policy, granular, 10)
    if D(sized["risk_budgets_usd"]["daily"]) != D("17.99"):
        raise AssertionError("floating loss double counted")
    result["projected_daily_loss_after_closed_and_floating_losses"] = {"snapshots": [partial], "decisions": [sized]}

    policy = account()
    policy.observe(START, 4790)
    draw = breaches(policy.observe(TOMORROW, 4790))
    draw_sized = allow(policy, order, 25)
    if not draw["drawdown_brake"]:
        raise AssertionError(draw)
    result["drawdown_brake"] = {"snapshots": [draw], "decisions": [draw_sized]}

    for stage, near, target in (("phase1", 5350, 5400), ("phase2", 5150, 5200)):
        policy = account(stage)
        near_mark = breaches(policy.observe(START, near, qualifying_days=1))
        near_size = allow(policy, order, 25)
        before_days = breaches(policy.observe(LATER, target, qualifying_days=1))
        lock = breaches(policy.observe(LATER, target, pending=[exposure(25)], qualifying_days=2))
        if (not near_mark["finish_line_brake"] or before_days["phase_entry_lock"]
                or not lock["cancel_pending_entries"]):
            raise AssertionError(lock)
        result[f"{stage}_finish_line_brake_and_lock"] = {
            "snapshots": [near_mark, before_days, lock],
            "decisions": [near_size, reject(policy, order, "phase_target_lock")]}

    policy = account(days=profile["qualifying_days_before_2026_10_12"])
    at_target = breaches(policy.observe(START, 5400, qualifying_days=2))
    after_days = breaches(policy.observe(LATER, 5400, qualifying_days=5))
    if at_target["phase_entry_lock"] or not after_days["phase_entry_lock"]:
        raise AssertionError(after_days)
    result["older_account_qualifying_days"] = {"snapshots": [at_target, after_days]}

    policy = account("funded")
    policy.observe(START, 5000)
    admitted = allow(policy, order, 50)
    gap = breaches(policy.observe(LATER, 5000, [exposure(50, 2000, -210, 0)]),
                   ("daily_loss",), ("aggregate_risk",))
    result["funded_gap_beyond_approved_stop"] = {"snapshots": [gap],
                                                "decisions": [admitted, reject(policy, order, "firm_loss_lock")]}

    policy = account()
    policy.observe(START, 4725)
    policy.observe(TOMORROW, 4725)
    admitted = allow(policy, granular, 20)
    gap = breaches(policy.observe("2026-11-03T10:00:00Z", 4725, [exposure(20, 2000, -135, 0)]),
                   ("total_loss",))
    result["gap_through_total_loss_floor"] = {"snapshots": [gap],
                                              "decisions": [admitted, reject(policy, order, "firm_loss_lock")]}

    for month, reset_hour in (("07", 21), ("11", 22)):
        policy = account()
        policy.observe(f"2026-{month}-02T09:00:00Z", 5000)
        admitted = allow(policy, order, 50)
        losing = exposure(50, 2000, -197, 0)
        before = breaches(policy.observe(f"2026-{month}-02T{reset_hour - 1}:59:59Z", 5120, [losing]))
        after = breaches(policy.observe(f"2026-{month}-02T{reset_hour}:00:00Z", 5120, [losing]))
        swapped = breaches(policy.observe(f"2026-{month}-02T{reset_hour}:00:01Z", 5115, [losing]),
                           ("daily_loss",))
        if (D(before["daily_loss_usd"]), D(after["daily_loss_usd"]), D(swapped["daily_loss_usd"])) != (
                D(77), D(197), D(202)):
            raise AssertionError(swapped)
        result[f"server_midnight_then_swap_month_{month}"] = {
            "snapshots": [before, after, swapped], "decisions": [admitted]}

    policy = account("reclassified")
    policy.observe(START, 5000)
    admitted = allow(policy, granular, 40)
    gap = breaches(policy.observe(LATER, 5000, [exposure(40, 4000, -60, 0)]), (), ("aggregate_risk",))
    result["reclassified_one_percent_gap"] = {"snapshots": [gap], "decisions": [admitted]}
    return result


def history_audit(profile, root):
    history = []
    evidence = root / "evidence/offline-research"
    for path in sorted(evidence.glob("*/receipt.json")):
        receipt = read(path)
        spec = receipt["job"]["spec"]
        ledgers = receipt["result"].get("ledgers")
        if not ledgers:
            continue
        trades = sorted((trade for year in ledgers.values() for trade in year["stress"]),
                        key=lambda trade: trade["entry_utc"])
        history.append((spec["candidate_id"], trades, spec.get("stop_pips") is not None, path))
    plan = read(root / "config/offline-research.json")
    prior = next(item for item in plan["reviewed_history"] if item["mechanism_id"] == "M01")
    path = Path(prior["artifact"])
    report = read(path)
    spec_path = path.with_name("m01-usdchf-momentum-spec.txt")
    if (hashlib.sha256(path.read_bytes()).hexdigest() != prior["artifact_sha256"]
            or hashlib.sha256(spec_path.read_bytes()).hexdigest() != report["spec_sha256"]
            or "No other filters,\nstops" not in spec_path.read_text(encoding="utf-8")):
        raise ValueError("M01 archive or its time-exit-only rules failed verification")
    history.append(("M01 USD/CHF", report["ledger"], False, path))

    results = []
    for name, trades, has_stop, path in history:
        if has_stop:
            results.append({"candidate": name, "trade_intents": len(trades),
                            "decision": "NEEDS_BROKER_INPUT_REPLAY", "source": str(path)})
            continue
        policy = StellarLiteRisk(profile)
        no_stop = Order(D(100000), ZERO, False)
        for trade in trades:
            policy.observe(trade["entry_utc"], profile["initial_balance_usd"])
            if policy.pre_order(no_stop).get("reason") != "missing_stop":
                raise AssertionError(name)
        results.append({"candidate": name, "trade_intents": len(trades), "admitted": 0,
                        "decision": "BLOCKED_MISSING_STOP", "source": str(path)})
    return results


def run(root=ROOT):
    profile_file = root / "config/generic-risk-profile.json"
    config = read(profile_file)["fundednext_profile"]
    runtime = read(root / "config/autopilot.json")
    if any(runtime[key] for key in ("live_trading", "broker_access", "demo_orders")):
        raise ValueError("account flags must remain offline")
    scenario_results = check_scenarios(config)
    report = {
        "decision": "OFFLINE_RISK_REPLAY_ONLY",
        "profile_sha256": hashlib.sha256(profile_file.read_bytes()).hexdigest(),
        "live_trading": False, "broker_access": False, "demo_orders": False,
        "scenarios": scenario_results, "history_audit": history_audit(config, root),
        "limitations": [
            "Synthetic account snapshots exercise the brakes and threshold gaps; they do not verify broker fills.",
            "Pending cancellation and exposure reduction are decision outputs. Severe scenarios retain exposure to show what happens if execution is delayed or gaps through the requested exit.",
            "Server midnight uses Europe/Athens as a GMT+2/+3 proxy.",
            "Funded exposure is a conservative proxy from stop loss and adverse floating exposure, excluding fees. FundedNext's dashboard calculation was not reproduced.",
            "Loss floors are treated as touched at equality. A one-cent headroom reserve prevents sizing an order exactly to an internal loss floor.",
            "Stopless historical trades are screened for eligibility. Their original economic ledgers and verdicts are not changed.",
        ],
    }
    publish(root / "evidence/risk/stellar-lite-offline-replay.json", report)
    return report


if __name__ == "__main__":
    import json

    report = run()
    summary = {
        "decision": report["decision"],
        "scenario_count": len(report["scenarios"]),
        "scenarios_with_firm_breaches_or_risk_flags": [
            name for name, result in report["scenarios"].items()
            if any(s["firm_loss_limit_breaches"] or s["funded_risk_proxy_flags"]
                   for s in result["snapshots"])
        ],
        "history": [{k: v for k, v in item.items() if k != "source"} for item in report["history_audit"]],
        "live_trading": False,
    }
    print(json.dumps(summary, indent=2))
