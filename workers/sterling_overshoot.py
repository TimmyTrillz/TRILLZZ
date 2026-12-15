"""One stopped GBP/USD cross-market overshoot test under the offline risk policy."""

from collections import Counter
from datetime import datetime, time, timedelta, timezone

from stellar_lite_risk import D, Exposure, Order, StellarLiteRisk, ZERO

ADAPTER = "gbp_cross_market_overshoot_v1"
PEERS = ("EURUSD", "AUDUSD")
YEARS = (2015, 2016, 2017)
BAR = timedelta(minutes=15)
LOT_UNITS = D(100000)


def index(rows):
    quotes = {datetime.fromisoformat(row["timestamp_utc"]): row for row in rows}
    if len(quotes) != len(rows):
        raise ValueError("duplicate canonical bar")
    return quotes


def mid(row):
    return (D(row["ask_open"]) + D(row["bid_open"])) / 2


def schedule(gbp_rows, peer_rows, hold):
    gbp = index(gbp_rows)
    peers = [index(peer_rows[pair]) for pair in PEERS]
    days = sorted({stamp.date() for stamp in gbp if stamp.hour == 13 and stamp.minute == 0 and stamp.weekday() < 5})
    jobs, missing_execution = [], []
    incomplete_anchors = 0
    for day in days:
        ref, end = (datetime.combine(day, time(hour), timezone.utc) for hour in (13, 14))
        if any(ref not in series or end not in series for series in [gbp, *peers]):
            incomplete_anchors += 1
            continue
        gbp_move, a, b = [(mid(series[end]) / mid(series[ref]) - 1) * 10000
                          for series in [gbp, *peers]]
        average = (a + b) / 2
        excess = gbp_move - average
        sign = 1 if average > 0 else -1
        if a * b <= 0 or abs(average) < 3 or excess * sign < 10:
            continue
        entry = end + BAR
        clocks = [entry + BAR * step for step in range(hold + 1)]
        if any(t not in gbp for t in clocks):
            missing_execution.append(day.isoformat())
            continue
        jobs.append((clocks, [gbp[t] for t in clocks], -sign, [str(x) for x in (gbp_move, a, b)]))
    return jobs, {
        "signals": len(jobs) + len(missing_execution), "complete": len(jobs),
        "days_with_missing_signal_anchors": incomplete_anchors, "missing_execution_dates": missing_execution,
    }


def simulate(job, events, profile, stage, mode):
    rules = job["spec"]
    policy = StellarLiteRisk(profile, stage)
    pip = D(str(rules["pip_size"]))
    stop_distance = D(str(rules["stop_pips"])) * pip
    stress_add = D(str(job["stress_extra_slippage_each_fill"])) * pip
    base_slip = D(str(rules["slippage_pips_each_fill"])) * pip
    yen_quote = rules["pair"] == "USDJPY"
    fee_per_lot = (D(str(job["commission_usd_per_standard_lot"])) if yen_quote
                   else D(str(rules["commission_pips_round_trip"])) * pip * LOT_UNITS)
    stress_slip = base_slip + stress_add
    slip = stress_slip if mode == "stress" else base_slip
    balance = peak = policy.initial
    max_drawdown = max_daily_loss = max_total_loss = max_funded_risk = ZERO
    entrants, rejected, incidents = [], [], []
    days = set()
    brakes = Counter()
    net, closed_count = Counter(), Counter()

    def in_usd(value, bid, ask):
        if not yen_quote or value == ZERO:
            return value
        return (value / (ask if value > 0 else bid)).quantize(D("0.000001"))

    def observe(now, positions=()):
        nonlocal peak, max_drawdown, max_daily_loss, max_total_loss, max_funded_risk
        point = policy.observe(now, balance, positions, qualifying_days=len(days))
        equity = D(point["equity_usd"])
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, peak - equity)
        max_daily_loss = max(max_daily_loss, D(point["daily_loss_usd"]))
        max_total_loss = max(max_total_loss, D(point["total_loss_usd"]))
        max_funded_risk = max(max_funded_risk, D(point["funded_risk_proxy_usd"] or "0"))
        if any(point[key] for key in ("internal_breaches", "firm_loss_limit_breaches",
                                      "funded_risk_proxy_flags")):
            incidents.append(point)
        return point

    for clocks, rows, side, moves in events:
        start = clocks[0]
        opening = rows[0]
        point = observe(start)
        for brake in ("drawdown_brake", "finish_line_brake", "phase_entry_lock"):
            brakes[brake] += int(point[brake])
        entry_quote = D(opening["ask_open" if side == 1 else "bid_open"])
        entry = entry_quote + side * slip
        stop = entry_quote - side * stop_distance
        open_bid, open_ask = D(opening["bid_open"]), D(opening["ask_open"])
        stop_price_risk = (stop_distance + 2 * stress_slip) * LOT_UNITS
        all_in_per_lot = -in_usd(-stop_price_risk, open_bid - stop_distance - 2 * stress_slip,
                                open_ask) + fee_per_lot
        notional_per_lot = LOT_UNITS if yen_quote else (open_ask + stress_slip) * LOT_UNITS
        order = policy.pre_order(Order(notional_per_lot, all_in_per_lot, True))
        if order["decision"] == "REJECT":
            rejected.append({"entry_utc": start.isoformat(), **order})
            continue
        lots = D(order["lots"])
        units = lots * LOT_UNITS
        fee = lots * fee_per_lot
        balance -= fee
        days.add(policy.day)
        planned = lots * all_in_per_lot
        adverse = ZERO
        side_name = "long" if side == 1 else "short"
        opening_liquidation = D(opening["bid_open" if side == 1 else "ask_open"])

        def exposure(mark, notional_ask, bid, ask):
            nonlocal adverse
            floating = in_usd((mark - entry) * units * side, bid, ask)
            adverse = max(adverse, -floating)
            remaining = -in_usd(-max(ZERO, (mark - (stop - side * stress_slip)) * units * side), bid, ask)
            stop_ex_fees = -in_usd(-max(ZERO, (entry - stop) * units * side), bid, ask)
            notional = units if yen_quote else max(notional_ask, mark) * units
            return Exposure(notional, floating, remaining,
                            planned, stop_ex_fees, adverse)

        observe(start, [exposure(opening_liquidation, open_ask, open_bid, open_ask)])
        for i, (clock, row) in enumerate(zip(clocks, rows)):
            bidask = "bid" if side == 1 else "ask"
            mark_open = D(row[f"{bidask}_open"])
            ask = D(row["ask_open"])
            conversion_bid, conversion_ask = D(row["bid_open"]), ask
            reason = None
            if (mark_open - stop) * side <= 0:
                mark, when, reason = mark_open, clock, "stop_at_crossed_open"
            elif i == len(clocks) - 1:
                mark, when, reason = mark_open, clock, "time_exit"
            else:
                mark = D(row["bid_low" if side == 1 else "ask_high"])
                when = clock + BAR - timedelta(microseconds=1)
                # The bar's extrema bound conversion when the exact stop tick is unknown.
                if yen_quote:
                    conversion_bid, conversion_ask = D(row["bid_low"]), D(row["ask_high"])
                if (mark - stop) * side <= 0:
                    reason = "protective_stop"
                    if mode == "base":
                        mark = stop
            point = observe(when, [exposure(mark, ask, conversion_bid, conversion_ask)])
            if reason is None and point["reduce_or_close_exposure_requested"]:
                reason = "risk_exit"
            if reason is not None:
                exit_fill = mark - side * slip
                gross = in_usd((exit_fill - entry) * units * side, conversion_bid, conversion_ask)
                balance += gross
                observe(when)
                result = gross - fee
                net[start.year] += result
                closed_count[start.year] += 1
                trade = {"entry_utc": start.isoformat(), "exit_utc": when.isoformat(),
                                 "side": side_name, "lots": str(lots), "net_usd": str(result),
                                 "stop": str(stop), "entry": str(entry),
                                 "exit": str(exit_fill), "exit_reason": reason, "commission_usd": str(fee),
                                 "pre_order": order}
                trade["signal" if isinstance(moves, dict) else "reference_moves_bps"] = moves
                if yen_quote:
                    trade.update({"exit_conversion_bid": str(conversion_bid),
                                  "exit_conversion_ask": str(conversion_ask)})
                entrants.append(trade)
                break
    return {
        "trades": entrants, "rejections": rejected, "breaches": incidents,
        "brake_signal_checks": dict(brakes),
        "years": {str(y): {"trades": closed_count[y], "net_usd": str(net[y])}
                  for y in job["development_years"]},
        "net_usd": str(balance - policy.initial),
        "max_marked_drawdown_usd": str(max_drawdown),
        "max_daily_loss_usd": str(max_daily_loss), "max_total_loss_usd": str(max_total_loss),
        "max_funded_risk_proxy_usd": str(max_funded_risk) if stage == "funded" else None,
        "stop_exits": sum(trade["exit_reason"].startswith(("stop_", "protective_stop")) for trade in entrants),
    }


def replay(job, prices, peers, profile):
    coverage = {}
    events = []
    for year in YEARS:
        eligible, coverage[year] = schedule(prices[year], {pair: peers[pair][year] for pair in PEERS},
                                            job["spec"]["max_hold_bars"])
        events.extend(eligible)
    return replay_accounts(job, events, coverage, profile)


def replay_accounts(job, events, coverage, profile):
    if any(row["complete"] < 0.95 * row["signals"] for row in coverage.values()):
        return "DATA_COVERAGE", {"coverage": coverage}
    runs = {f"{stage}_{mode}": simulate(job, events, profile, stage, mode)
            for stage in ("phase1", "funded") for mode in ("base", "stress")}
    if any(s["breaches"] for s in runs.values()):
        verdict = "ACCOUNT_RISK_BREACH"
    elif any(year["trades"] < job["min_trades_per_year"]
             for s in runs.values() for year in s["years"].values()):
        verdict = "LOW_SAMPLE"
    elif any(D(year["net_usd"]) <= 0 for s in runs.values() for year in s["years"].values()):
        verdict = "AFTER_COST_LOSS"
    elif any(D(s["max_marked_drawdown_usd"]) > D(str(job["max_drawdown_usd"])) for s in runs.values()):
        verdict = "DRAWDOWN"
    else:
        verdict = "DEVELOPMENT_PASS"
    return verdict, {"coverage": coverage, "account_replays": runs}
