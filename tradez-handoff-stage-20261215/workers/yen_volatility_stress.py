"""Short USD/JPY after the US implied-volatility curve steepens toward the front."""

import csv
import io
from datetime import date, datetime, time, timedelta, timezone

from sterling_overshoot import BAR, D, index, replay_accounts

ADAPTER = "usdjpy_volatility_curve_compression_v1"
PEERS = ()
YEARS = (2023, 2024)
SIGNAL_FILES = ("VIXCLS", "VXVCLS")


def series(data, name):
    if not data:
        raise ValueError(f"missing {name} archive")
    result = {}
    for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
        if row[name] in ("", "."):
            continue
        day = date.fromisoformat(row["observation_date"])
        value = D(row[name])
        if day in result or not value.is_finite() or value <= 0:
            raise ValueError(f"invalid {name} observation on {day}")
        result[day] = value
    return result


def signals(archives):
    front, back = (series(archives[name], name) for name in SIGNAL_FILES)
    paired_days = sorted(front.keys() & back.keys())
    for year in YEARS:
        if sum(day.year == year for day in paired_days) < 240:
            raise ValueError(f"insufficient volatility observations in {year}")
    ratios = [front[day] / back[day] for day in paired_days]
    result = {}
    limit = D("0.05")
    for i in range(6, len(ratios)):
        change = ratios[i] - ratios[i - 5]
        if change < limit or ratios[i - 1] - ratios[i - 6] >= limit:
            continue
        day = paired_days[i] + timedelta(days=1)
        while day.weekday() > 4:
            day += timedelta(days=1)
        if day.year in YEARS:
            result[day] = (paired_days[i], ratios[i], change)
    return result


def schedule(quotes, opportunities, year, hold):
    events, missing = [], []
    for day, (source, ratio, change) in opportunities.items():
        if day.year != year:
            continue
        entry = datetime.combine(day, time(13), timezone.utc)
        clocks = [entry + BAR * i for i in range(hold + 1)]
        if any(stamp not in quotes for stamp in clocks):
            missing.append(day.isoformat())
            continue
        events.append((clocks, [quotes[t] for t in clocks], -1,
                       {"source_close_date": str(source), "vix_to_vix3m": str(ratio),
                        "five_observation_ratio_change": str(change)}))
    return events, {"signals": len(events) + len(missing), "complete": len(events),
                    "missing_execution_dates": missing}


def replay(job, prices, _peers, profile, *, signal_archives):
    if profile["gross_notional_entry_buffer_usd"] != 100:
        raise ValueError("this frozen replay requires its $100 notional sizing buffer")
    opportunities = signals(signal_archives)
    coverage = {}
    events = []
    for year in YEARS:
        subset, coverage[year] = schedule(index(prices[year]), opportunities, year,
                                           job["spec"]["max_hold_bars"])
        events.extend(subset)
    return replay_accounts(job, events, coverage, profile)
