"""Delete stored data once it is no longer needed. Runs by itself after each weekly brief."""
import logging
import re
from datetime import time, timedelta

import yaml

from .language import LANGUAGES
from .pipeline import run_time
from .content import CONTENT, PLACE

log = logging.getLogger("cti")
KEEP = {"raw": 30, "added": 365, "tables": 400, "briefs": 400, "landscape": "forever"}        # days
LEAST = 30
DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
MOST_AT_ONCE = 2000
RUN = r"(?P<run>\d{8}T\d{6}Z)"
# Only files with exactly these names are ever deleted. State, the inbox and anything unknown are not touched.
AREAS = (("added", "raw/", re.compile(rf"raw/\d{{4}}/\d\d/\d\d/{RUN}/manual\.reports\.jsonl")),
         ("raw", "raw/", re.compile(rf"raw/\d{{4}}/\d\d/\d\d/{RUN}/[a-z][a-z0-9_]*\.(feed|articles)\.jsonl")),
         ("tables", "items/", re.compile(rf"items/year=\d{{4}}/month=\d\d/{RUN}\.parquet")),
         ("tables", "iocs/", re.compile(rf"iocs/year=\d{{4}}/month=\d\d/{RUN}\.parquet")),
         ("briefs", "brief/", re.compile(rf"brief/{RUN}\.(?:en|uk|check)\.md")))


def load_settings(folder=CONTENT):
    path = folder / "my_settings.yaml"
    try:
        settings = (yaml.safe_load(path.read_text("utf-8")) if path.is_file() else None) or {}
    except yaml.YAMLError as err:
        raise SystemExit(f"my_settings.yaml is not valid YAML: {err}") from None
    if not isinstance(settings, dict) or set(settings) - {"keep_days", "language", "brief", "draft"} or not isinstance(settings.get("keep_days") or {}, dict):
        raise SystemExit("my_settings.yaml takes keep_days, language, brief and draft")
    if settings.get("draft", "issue") not in ("issue", "none"):
        raise SystemExit("my_settings.yaml: draft is issue or none")
    if settings.get("language", "en") not in LANGUAGES:
        raise SystemExit(f"my_settings.yaml: language is one of {', '.join(LANGUAGES)}")
    mine = settings.get("keep_days") or {}
    for name, days in mine.items():
        if name not in KEEP or not (days == "forever" or (type(days) is int and days >= LEAST)):
            raise SystemExit(f"my_settings.yaml: keep_days takes {', '.join(KEEP)}, each \"forever\" or at least {LEAST}. Wrong: {name}: {days}")
    return {**KEEP, **mine}, settings.get("language", "en")


def load_keep(folder=CONTENT):
    return load_settings(folder)[0]


def wants_issue(folder=CONTENT):
    """Should each weekly brief open an issue to be approved in? Not if the bulletin is written elsewhere."""
    load_settings(folder)
    path = folder / "my_settings.yaml"
    return ((yaml.safe_load(path.read_text("utf-8")) if path.is_file() else None) or {}).get("draft", "issue") == "issue"


def load_cadence(folder=CONTENT):
    """(weekday, time, time zone) of the weekly brief."""
    load_settings(folder)
    path = folder / "my_settings.yaml"
    brief = ((yaml.safe_load(path.read_text("utf-8")) if path.is_file() else None) or {}).get("brief") or {}
    wrong = SystemExit("my_settings.yaml: brief takes a day, such as thursday, and a time, such as \"14:00\"")
    if not isinstance(brief, dict) or set(brief) - {"day", "time"}:
        raise wrong
    day, at = str(brief.get("day", DAYS[0])).lower(), brief.get("time", "06:00")
    if type(at) is int:         # YAML reads 14:00 without quotes as 840
        at = f"{at // 60:02d}:{at % 60:02d}"
    if day not in DAYS or not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", str(at)):
        raise wrong
    return DAYS.index(day), time(*map(int, at.split(":"))), PLACE.zone


def old_files(store, state, now, keep):
    """Everything past its time, oldest first."""
    out, listed = [], {}
    for name, prefix, pattern in AREAS:
        if keep[name] == "forever":
            continue
        for key in listed.setdefault(prefix, store.list(prefix)):
            if not (m := pattern.fullmatch(key)):
                continue
            if name == "tables" and m["run"] > state.get("last_brief", ""):
                continue            # not shown to you yet
            if run_time(m["run"]) < now - timedelta(days=keep[name]):
                out.append((m["run"], key))
    return [key for _, key in sorted(out)]


def clean(store, state, now, keep):
    keys = old_files(store, state, now, keep)[:MOST_AT_ONCE]
    for key in keys:
        store.delete(key)
    state["cleaned"] = now.isoformat()
    return keys
