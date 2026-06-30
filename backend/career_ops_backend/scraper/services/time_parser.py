"""Parses relative posted-time strings like '3 days ago' into datetimes."""

import re
from datetime import datetime, timedelta, timezone


def parse_posted_text(text: str | None) -> datetime | None:
    """Best-effort parse of scraped relative time text into a UTC datetime.

    Handles: "today", "yesterday", "X hour(s) ago", "X day(s) ago",
    "X week(s) ago", "X month(s) ago", "X year(s) ago".
    Returns None if it can't be parsed (caller should fall back to created_at).
    """
    if not text:
        return None

    t = text.strip().lower()
    now = datetime.now(timezone.utc)

    if "today" in t or "just posted" in t or "new" in t and "ago" not in t:
        return now
    if "yesterday" in t:
        return now - timedelta(days=1)

    match = re.search(r"(\d+)\s*\+?\s*(hour|hr|day|week|wk|month|mo|year|yr)s?\s*ago", t)
    if not match:
        return None

    amount = int(match.group(1))
    unit = match.group(2)

    if unit in ("hour", "hr"):
        return now - timedelta(hours=amount)
    if unit in ("day",):
        return now - timedelta(days=amount)
    if unit in ("week", "wk"):
        return now - timedelta(weeks=amount)
    if unit in ("month", "mo"):
        return now - timedelta(days=amount * 30)
    if unit in ("year", "yr"):
        return now - timedelta(days=amount * 365)

    return None


def format_relative_time(dt: datetime | None) -> str | None:
    """Converts a stored datetime back into a human-friendly relative string
    for display, e.g. '3 days ago'. Used so the UI stays fresh without
    needing to rewrite the DB constantly."""
    if not dt:
        return None

    now = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    delta = now - dt
    seconds = delta.total_seconds()

    if seconds < 0:
        return "just now"
    if seconds < 3600:
        minutes = int(seconds // 60)
        return "just now" if minutes < 1 else f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    if seconds < 86400:
        hours = int(seconds // 3600)
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    if seconds < 86400 * 30:
        days = int(seconds // 86400)
        return f"{days} day{'s' if days != 1 else ''} ago"
    if seconds < 86400 * 365:
        months = int(seconds // (86400 * 30))
        return f"{months} month{'s' if months != 1 else ''} ago"

    years = int(seconds // (86400 * 365))
    return f"{years} year{'s' if years != 1 else ''} ago"