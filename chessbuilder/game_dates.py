"""Personal PGNs use ISO civil days or explicit UTC instants."""
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import HTTPException


def game_date(headers):
    for key in ("UTCDate", "Date"):
        value = headers.get(key, "")
        if not re.fullmatch(r"[0-9]{4}\.[0-9]{2}\.[0-9]{2}", value):
            continue
        try:
            day = date.fromisoformat(value.replace(".", "-"))
        except ValueError:
            continue
        clock = headers.get("UTCTime", "")
        if key == "UTCDate" and re.fullmatch(r"[0-9]{2}:[0-9]{2}:[0-9]{2}", clock):
            try:
                return datetime.fromisoformat(f"{day}T{clock}+00:00").isoformat()
            except ValueError:
                pass
        return day.isoformat()
    return None


def zone(tz):
    try:
        return ZoneInfo(tz)
    except (ValueError, ZoneInfoNotFoundError, OSError):
        raise HTTPException(422, "Fuso horário inválido")


def date_filters(clauses, args, start, end, tz):
    local = zone(tz)
    if not start and not end:
        return
    clauses.append("g.date_uncertain=0")
    # Bound each day independently. A local day can be shorter or longer than 24 hours.
    for raw, op in ((start, ">="), (end, "<")):
        if not raw:
            continue
        try:
            day = date.fromisoformat(raw) + timedelta(days=int(op == "<"))
            utc = datetime.combine(day, datetime.min.time(), local).astimezone(timezone.utc)
        except (ValueError, OverflowError):
            raise HTTPException(422, "Data inválida")
        clauses.append(f"((length(g.played_at)=10 AND g.played_at{op}?) OR "
                       f"(length(g.played_at)>10 AND g.played_at{op}?))")
        args.extend((day.isoformat(), utc.isoformat(timespec="seconds")[:19]))
