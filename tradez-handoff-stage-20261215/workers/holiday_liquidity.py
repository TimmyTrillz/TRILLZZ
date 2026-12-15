"""GBP/USD reversal on dates with exactly one home banking centre on holiday."""

import json
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

ADAPTER = "gbp_bank_holiday_reversal_v1"
YEARS = (2015, 2016, 2017)


def signals(archive):
    if not archive:
        raise ValueError("local bank holiday calendar is missing")
    closures = {}
    for row in json.loads(archive):
        if row["country"] not in {"GBP", "USD"} or row["event"] != "Bank Holiday":
            continue
        day = datetime.fromisoformat(row["timestamp_utc"]).date()
        if day.year in YEARS:
            closures.setdefault(day, set()).add(row["country"])
    for year in YEARS:
        for country in ("GBP", "USD"):
            if sum(country in currencies for day, currencies in closures.items() if day.year == year) < 7:
                raise ValueError(f"incomplete {country} holiday calendar for {year}")
    return closures


def schedule(rows, year, closures, hold):
    london = ZoneInfo("Europe/London")
    quotes = {datetime.fromisoformat(row["timestamp_utc"]): row for row in rows}
    if len(quotes) != len(rows):
        raise ValueError(f"{year} canonical data has duplicate bar timestamps")

    def instant(day, hour, minute=0):
        return datetime.combine(day, time(hour, minute), london).astimezone(timezone.utc)

    def midpoint(quote):
        return (Decimal(quote["bid_open"]) + Decimal(quote["ask_open"])) / 2

    def observation(day):
        start = instant(day, 12)
        anchors = (instant(day, 8), instant(day, 11, 45))
        if any(t not in quotes for t in anchors) or any(
            start + timedelta(minutes=15 * i) not in quotes for i in range(hold + 1)
        ):
            return None
        move = midpoint(quotes[anchors[1]]) - midpoint(quotes[anchors[0]])
        if move == 0:
            return {}
        return {"entry_utc": start.isoformat(), "side": "short" if move > 0 else "long",
                "morning_move_pips": str(move * 10000)}

    eligible = sorted(day for day, countries in closures.items() if (
        day.year == year and day.weekday() < 5 and len(countries) == 1))
    candidate, controls, matches = {}, {}, {}
    missing, ties, unmatched = [], [], []
    for day in eligible:
        signal = observation(day)
        if signal is None:
            missing.append(day.isoformat())
            continue
        if not signal:
            ties.append(day.isoformat())
            continue
        candidate[day] = dict(signal, closed_centre=next(iter(closures[day])))
        alternatives = []
        for shift in range(-42, 43, 7):
            other = day + timedelta(days=shift)
            if other.year != year or other in closures:
                continue
            control = observation(other)
            if control and control["side"] == signal["side"]:
                alternatives.append((abs(shift), other, control))
        selected = sorted(alternatives)[:2]
        if not selected:
            unmatched.append(day.isoformat())
            continue
        matches[day.isoformat()] = [other.isoformat() for _, other, _ in selected]
        controls.update({other: control for _, other, control in selected})
    coverage = {"signals": len(eligible) - len(ties), "complete": len(candidate),
                "missing": missing, "ties": ties, "unmatched": unmatched}
    return candidate, controls, matches, coverage
