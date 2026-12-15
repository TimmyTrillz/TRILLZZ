"""Offline AUD/USD replay for the frozen CFTC asset-manager divergence rule."""

import csv
import io
import zipfile
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal

import tick_execution

ADAPTER = "cot_asset_manager_divergence_v1"


def signals(archive):
    if not archive:
        raise ValueError("local CFTC Traders in Financial Futures archive is missing")
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as zf:
            raw = zf.read("F_TFF_2006_2016.txt")
    except (zipfile.BadZipFile, KeyError) as error:
        raise ValueError("local CFTC archive is invalid") from error
    positions = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if row["CFTC_Contract_Market_Code"].strip() != "232741":
            continue
        report = datetime.strptime(row["As_of_Date_In_Form_YYMMDD"].strip().zfill(6), "%y%m%d").date()
        interest = Decimal(row["Open_Interest_All"])
        if interest <= 0 or report in positions:
            raise ValueError("invalid or duplicate CFTC AUD futures snapshot")
        manager = Decimal(row["Asset_Mgr_Positions_Long_All"]) - Decimal(row["Asset_Mgr_Positions_Short_All"])
        leveraged = Decimal(row["Lev_Money_Positions_Long_All"]) - Decimal(row["Lev_Money_Positions_Short_All"])
        positions[report] = (manager / interest, leveraged / interest)
    dates = sorted(positions)
    if not dates or dates[0].year > 2014 or dates[-1].year < 2016:
        raise ValueError("CFTC archive does not span the frozen development calendar")
    result = {}
    for idx, report in enumerate(dates[4:], 4):
        old, previous = dates[idx - 4], dates[idx - 1]
        if not 25 <= (report - old).days <= 32 or not 5 <= (report - previous).days <= 9:
            continue
        manager, leveraged = positions[report]
        change = manager - positions[old][0]
        latest_fund_change = leveraged - positions[previous][1]
        if change * latest_fund_change >= 0:
            continue
        day = report + timedelta(days=7)
        if day.weekday() < 5:
            result[day] = {
                "side": "long" if change > 0 else "short",
                "report_date": report.isoformat(),
                "manager_change_4_reports": str(change),
                "leveraged_change_1_report": str(latest_fund_change),
            }
    return result


def replay(rows, year, setups, signal_days, *, include_baselines=True):
    quotes = {tick_execution.instant(row["timestamp_utc"]): row for row in rows}
    if len(quotes) != len(rows):
        raise ValueError(f"{year} canonical data has duplicate bar timestamps")
    spec = setups["base"]
    ledgers = {mode: [] for mode in setups}
    baselines = {"long": [], "short": []} if include_baselines else {}
    missing = []
    scheduled = 0
    for day, signal in signal_days.items():
        if day.year != year:
            continue
        scheduled += 1
        start = (tick_execution.instant(signal["entry_utc"]) if "entry_utc" in signal
                 else datetime.combine(day, time(spec["entry_hour_utc"]), timezone.utc))
        instants = [start + timedelta(minutes=15 * step) for step in range(spec["max_hold_bars"] + 1)]
        if any(t not in quotes for t in instants):
            missing.append(day.isoformat())
            continue
        opens = [{"timestamp_utc": t, "bid": quotes[t]["bid_open"], "ask": quotes[t]["ask_open"]}
                 for t in instants]
        order = {"entry_utc": start, "deadline_utc": instants[-1], "max_gap_seconds": 900}
        for mode, rules in setups.items():
            trade = tick_execution.simulate(opens, dict(rules, **order, side=signal["side"]))
            trade["net_pips"] = float(trade["net_pips"])
            long = signal["side"] == "long"
            sign = 1 if long else -1
            liquidation_side = "bid" if long else "ask"
            unit = Decimal(str(rules["pip_size"]))
            costs = Decimal(str(rules["slippage_pips_each_fill"])) + Decimal(str(rules["commission_pips_round_trip"]))
            entry = Decimal(trade["entry"])
            trade["bar_open_liquidation_pips"] = [
                float((Decimal(quote[liquidation_side]) - entry) * sign / unit - costs)
                for quote in opens
            ]
            ledgers[mode].append(dict(trade, **signal))
        for side in baselines:
            trade = tick_execution.simulate(opens, dict(setups["stress"], **order, side=side))
            trade["net_pips"] = float(trade["net_pips"])
            baselines[side].append(trade)
    coverage = {"signals": scheduled, "complete": scheduled - len(missing), "missing": missing}
    return ledgers, baselines, coverage
