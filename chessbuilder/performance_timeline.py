"""Calendar intervals and count-based time series for observed opportunities."""
from bisect import bisect_right
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException

Interval = Literal["day", "week", "month", "semester", "year"]


def shift_period(start, interval, shift):
    if interval in ("day", "week"):
        return start + timedelta(days=shift * (7 if interval == "week" else 1))
    months = {"month": 1, "semester": 6, "year": 12}[interval]
    year, month = divmod(start.year * 12 + start.month - 1 + months * shift, 12)
    return date(year, month + 1, 1)


def period_start(day, interval):
    if interval == "day":
        return day
    if interval == "week":
        return day - timedelta(days=day.weekday())
    month = {"month": day.month, "semester": 1 if day.month <= 6 else 7, "year": 1}[interval]
    return day.replace(month=month, day=1)


def calendar_window(interval, periods, end, tz):
    try:
        zone = ZoneInfo(tz)
        today = datetime.now(zone).date()
        last = end or today
        current = period_start(last, interval)
        starts = [shift_period(current, interval, index) for index in range(1-periods, 1)]
        full_end = shift_period(current, interval, 1) - timedelta(days=1)
    except (ValueError, OverflowError, ZoneInfoNotFoundError):
        raise HTTPException(422, "Data ou fuso horário inválido para este período") from None
    ends = [start - timedelta(days=1) for start in starts[1:]] + [last]
    return zone, starts, ends, last < full_end or last == today


def local_day(value, zone):
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(value)
    except ValueError:
        return None
    if len(value) == 10:
        return stamp.date()
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(zone).date()


def query_bounds(window):
    _, starts, ends, _ = window
    # Stored timestamps use UTC. Include both boundary days and assign the
    # exact bucket after converting to the viewer's time zone.
    start = date.fromordinal(max(date.min.toordinal(), starts[0].toordinal()-1))
    end = date.fromordinal(min(date.max.toordinal(), ends[-1].toordinal()+2))
    return start.isoformat(), end.isoformat()


def timeline(window, events):
    zone, starts, ends, partial = window
    counts = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for timestamp, perspective, theme, phase, speed, correct in events:
        day = local_day(timestamp, zone)
        if day is None or not starts[0] <= day <= ends[-1]:
            continue
        index = bisect_right(starts, day) - 1
        counts[(perspective, theme, phase, speed)][index][0 if correct else 1] += 1
    return {
        "periods": [{"start": start, "end": end, "partial": partial and end == ends[-1]}
                    for start, end in zip(starts, ends)],
        "series": [{"perspective": perspective, "theme": theme, "phase": phase, "speed": speed,
                    "points": [{"period": index, "correct": correct, "incorrect": incorrect}
                               for index, (correct, incorrect) in sorted(points.items())]}
                   for (perspective, theme, phase, speed), points in sorted(counts.items())],
    }
