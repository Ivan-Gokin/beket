"""Delete stored data once it is no longer needed. Runs by itself after each weekly brief."""
import logging
import re
from datetime import timedelta

import yaml

from .language import LANGUAGES
from .pipeline import run_time
from .content import CONTENT

log = logging.getLogger("cti")
KEEP = {"raw": 30, "added": 365, "tables": 400, "briefs": 400, "landscape": "forever"}        # days
LEAST = 30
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
    if not isinstance(settings, dict) or set(settings) - {"keep_days", "language"} or not isinstance(settings.get("keep_days") or {}, dict):
        raise SystemExit("my_settings.yaml takes two settings, keep_days and language")
    if settings.get("language", "en") not in LANGUAGES:
        raise SystemExit(f"my_settings.yaml: language is one of {', '.join(LANGUAGES)}")
    mine = settings.get("keep_days") or {}
    for name, days in mine.items():
        if name not in KEEP or not (days == "forever" or (type(days) is int and days >= LEAST)):
            raise SystemExit(f"my_settings.yaml: keep_days takes {', '.join(KEEP)}, each \"forever\" or at least {LEAST}. Wrong: {name}: {days}")
    return {**KEEP, **mine}, settings.get("language", "en")


def load_keep(folder=CONTENT):
    return load_settings(folder)[0]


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
