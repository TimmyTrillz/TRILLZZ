"""Follow a persistent EUR/USD weekend repricing after Asian trading."""

from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sterling_overshoot import BAR, D, YEARS, index, mid, replay_accounts

ADAPTER = "eur_weekend_gap_continuation_v1"
PEERS = ()
PIP = D("0.0001")


def schedule(quotes, year, hold):
    new_york = ZoneInfo("America/New_York")
    mondays = sorted({stamp.date() for stamp in quotes
                      if stamp.year == year and stamp.weekday() == 0 and stamp.hour == 6 and stamp.minute == 45})
    jobs, missing_execution = [], []
    incomplete_anchors = 0
    for day in mondays:
        friday = datetime.combine(day - timedelta(days=3), time(16, 45), new_york).astimezone(timezone.utc)
        sunday = datetime.combine(day - timedelta(days=1), time(17), new_york).astimezone(timezone.utc)
        before_entry = datetime.combine(day, time(6, 45), timezone.utc)
        candidates = [sunday + BAR * step for step in range(4)]
        reopen = next((stamp for stamp in candidates if stamp in quotes), None)
        if friday not in quotes or reopen is None:
            incomplete_anchors += 1
            continue
        prior = mid(quotes[friday])
        gap = mid(quotes[reopen]) - prior
        retained = mid(quotes[before_entry]) - prior
        side = 1 if gap > 0 else -1
        if abs(gap) < 8 * PIP or retained * side < abs(gap) / 2:
            continue
        entry = before_entry + BAR
        clocks = [entry + BAR * step for step in range(hold + 1)]
        if any(stamp not in quotes for stamp in clocks):
            missing_execution.append(day.isoformat())
            continue
        anchor_moves = [str(gap / prior * 10000), str(retained / prior * 10000)]
        jobs.append((clocks, [quotes[stamp] for stamp in clocks], side, anchor_moves))
    return jobs, {
        "observed_mondays": len(mondays), "signals": len(jobs) + len(missing_execution),
        "complete": len(jobs), "days_with_missing_signal_anchors": incomplete_anchors,
        "missing_execution_dates": missing_execution,
    }


def replay(job, prices, _peers, profile):
    quotes = index([row for year in YEARS for row in prices[year]])
    coverage = {}
    events = []
    for year in YEARS:
        eligible, coverage[year] = schedule(quotes, year, job["spec"]["max_hold_bars"])
        events.extend(eligible)
    decision, result = replay_accounts(job, events, coverage, profile)
    result["reference_moves_bps_fields"] = ["weekend_gap", "gap_retained_by_06_45_utc"]
    return decision, result
