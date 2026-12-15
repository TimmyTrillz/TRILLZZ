"""GBP/USD signals from archived UK Average Earnings Index surprises."""

import csv
import io
from collections import Counter
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

ADAPTER = "uk_wage_surprise_v1"
YEARS = (2015, 2016, 2017)


def signals(archive):
    if not archive:
        raise ValueError("local economic calendar is missing")
    london = ZoneInfo("Europe/London")
    months = Counter()
    result = {}
    for row in csv.DictReader(io.StringIO(archive.decode("utf-8-sig"))):
        if row["Currency"] != "GBP" or row["Event"] != "Average Earnings Index 3m/y":
            continue
        if row["DateTime"][:4] not in {str(year) for year in YEARS}:
            continue
        release = datetime.fromisoformat(row["DateTime"])
        if release.utcoffset() is None:
            raise ValueError("calendar release requires a UTC offset")
        release = release.astimezone(london)
        if release.time() != time(9, 30) or release.weekday() > 4:
            raise ValueError(f"unexpected UK wage release clock on {release.date()}")
        months[release.year, release.month] += 1
        try:
            actual, forecast = [Decimal(row[key].strip().removesuffix("%"))
                                for key in ("Actual", "Forecast")]
            if not actual.is_finite() or not forecast.is_finite():
                raise ValueError("actual and forecast must be finite")
        except InvalidOperation as error:
            raise ValueError(f"missing wage actual or forecast on {release.date()}") from error
        surprise = actual - forecast
        if surprise == 0:
            continue
        result[release.date()] = {
            "side": "long" if surprise > 0 else "short",
            "release_utc": release.astimezone(timezone.utc).isoformat(),
            "entry_utc": (release + timedelta(minutes=30)).astimezone(timezone.utc).isoformat(),
            "actual_pct": str(actual), "forecast_pct": str(forecast),
            "surprise_percentage_points": str(surprise),
        }
    expected = {(year, month): 1 for year in YEARS for month in range(1, 13)}
    if months != expected:
        raise ValueError("expected one UK wage release per month in 2015–2017")
    return dict(sorted(result.items()))
