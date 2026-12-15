"""Stopped AUD/USD replay after Chinese manufacturing PMI surprises."""

import csv
import io
from collections import Counter
from datetime import datetime, time, timezone
from decimal import InvalidOperation
from zoneinfo import ZoneInfo

from sterling_overshoot import BAR, D, index, replay_accounts

ADAPTER = "aud_china_pmi_spillover_v1"
PEERS = ()
YEARS = (2016, 2017)
USES_SIGNAL_ARCHIVE = True


def releases(archive):
    if not archive:
        raise ValueError("local China PMI calendar is missing")
    shanghai = ZoneInfo("Asia/Shanghai")
    counts = Counter()
    entries = {}
    seen = set()
    year_strings = {str(year) for year in YEARS}
    for item in csv.DictReader(io.StringIO(archive.decode("utf-8-sig"))):
        if (item["Currency"] != "CNY" or item["Event"] != "Caixin Manufacturing PMI"
                or item["DateTime"][:4] not in year_strings):
            continue
        stamp = datetime.fromisoformat(item["DateTime"])
        if stamp.utcoffset() is None:
            raise ValueError("PMI archive timestamp lacks an offset")
        local = stamp.astimezone(shanghai)
        if local.time() != time(9, 45) or local.date() in seen:
            raise ValueError(f"unexpected clock or duplicate PMI release for {local.date()}")
        seen.add(local.date())
        counts[local.year] += 1
        try:
            actual, forecast = (D(item[key]) for key in ("Actual", "Forecast"))
        except InvalidOperation as error:
            raise ValueError(f"invalid PMI data for {local.date()}") from error
        if not all(value.is_finite() and 0 < value <= 100 for value in (actual, forecast)):
            raise ValueError(f"invalid PMI figures for {local.date()}")
        if local.weekday() < 5 and actual != forecast:
            entries[(local + BAR).astimezone(timezone.utc)] = (stamp.astimezone(timezone.utc), actual, forecast)
    if counts != {year: 12 for year in YEARS}:
        raise ValueError("expected twelve releases in each development year")
    return entries


def schedule(quotes, entries, year, hold):
    jobs, missing = [], []
    for start, (release, actual, forecast) in sorted(entries.items()):
        if start.year != year:
            continue
        clocks = [start + BAR * step for step in range(hold + 1)]
        if any(stamp not in quotes for stamp in clocks):
            missing.append(start.date().isoformat())
            continue
        jobs.append((clocks, [quotes[stamp] for stamp in clocks], 1 if actual > forecast else -1,
                     {"release_utc": release.isoformat(), "actual_pmi": str(actual),
                      "archived_forecast": str(forecast), "surprise_index_points": str(actual - forecast)}))
    return jobs, {"signals": len(jobs) + len(missing), "complete": len(jobs),
                  "missing_execution_dates": missing}


def replay(job, prices, _peers, profile, *, signal_archive):
    if profile["gross_notional_entry_buffer_usd"] != 100:
        raise ValueError("this frozen replay requires its $100 notional entry buffer")
    entries = releases(signal_archive)
    coverage = {}
    jobs = []
    for year in YEARS:
        subset, coverage[year] = schedule(index(prices[year]), entries, year, job["spec"]["max_hold_bars"])
        jobs.extend(subset)
    return replay_accounts(job, jobs, coverage, profile)
