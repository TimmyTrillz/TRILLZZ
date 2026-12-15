"""Follow EUR/USD's first-hour conference repricing after an unchanged ECB rate."""

import csv
import io
from collections import Counter
from datetime import datetime, time, timezone
from decimal import InvalidOperation
from zoneinfo import ZoneInfo

from sterling_overshoot import BAR, D, YEARS, index, mid, replay_accounts

ADAPTER = "eur_ecb_conference_followthrough_v1"
PEERS = ()
USES_SIGNAL_ARCHIVE = True


def meeting_dates(archive):
    if not archive:
        raise ValueError("local economic calendar is missing")
    berlin = ZoneInfo("Europe/Berlin")
    meetings = {}
    years = {str(year) for year in YEARS}
    for row in csv.DictReader(io.StringIO(archive.decode("utf-8-sig"))):
        if (row["Currency"] != "EUR" or row["Event"] != "Main Refinancing Rate"
                or row["DateTime"][:4] not in years):
            continue
        local = datetime.fromisoformat(row["DateTime"])
        if local.utcoffset() is None:
            raise ValueError("ECB policy calendar timestamp lacks an offset")
        local = local.astimezone(berlin)
        day = local.date()
        if local.time() != time(13, 45) or day in meetings:
            raise ValueError(f"unexpected clock or duplicate ECB decision for {day}")
        try:
            actual, previous = (D(row[name].strip().removesuffix("%")) for name in ("Actual", "Previous"))
        except InvalidOperation as error:
            raise ValueError(f"invalid main refinancing rate for {day}") from error
        if not actual.is_finite() or not previous.is_finite():
            raise ValueError(f"non-finite main refinancing rate for {day}")
        meetings[day] = actual == previous
    if Counter(day.year for day in meetings) != {year: 8 for year in YEARS}:
        raise ValueError("expected eight archived ECB decisions in each development year")
    return meetings


def schedule(quotes, meetings, year, hold):
    berlin = ZoneInfo("Europe/Berlin")
    jobs, missing_execution = [], []
    unchanged = sorted(day for day, equal in meetings.items() if equal and day.year == year)
    anchor_missing = 0
    for day in unchanged:
        pre, post = (datetime.combine(day, clock, berlin).astimezone(timezone.utc)
                     for clock in (time(14, 30), time(15, 30)))
        if pre not in quotes or post not in quotes:
            anchor_missing += 1
            continue
        move = (mid(quotes[post]) / mid(quotes[pre]) - 1) * 10000
        if abs(move) < 8:
            continue
        start = post + BAR
        clocks = [start + BAR * i for i in range(hold + 1)]
        if any(t not in quotes for t in clocks):
            missing_execution.append(str(day))
            continue
        jobs.append((clocks, [quotes[t] for t in clocks], 1 if move > 0 else -1, [str(move)]))
    return jobs, {"unchanged_rate_dates": len(unchanged), "signals": len(jobs) + len(missing_execution),
                  "complete": len(jobs), "days_with_missing_signal_anchors": anchor_missing,
                  "missing_execution_dates": missing_execution}


def replay(job, prices, _peers, profile, *, signal_archive):
    if profile["gross_notional_entry_buffer_usd"] != 100:
        raise ValueError("this frozen replay requires its $100 notional entry buffer")
    meetings = meeting_dates(signal_archive)
    coverage = {}
    trades = []
    for year in YEARS:
        subset, coverage[year] = schedule(index(prices[year]), meetings, year, job["spec"]["max_hold_bars"])
        trades.extend(subset)
    if any(row["days_with_missing_signal_anchors"] for row in coverage.values()):
        return "DATA_COVERAGE", {"coverage": coverage}
    decision, result = replay_accounts(job, trades, coverage, profile)
    result["reference_moves_bps_fields"] = ["14_30_to_15_30_frankfurt_eurusd_move"]
    return decision, result
