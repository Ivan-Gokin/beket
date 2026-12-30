"""What reports say when somebody reads them in full, and when a group was last active. Both come from content/, and both beat the word rules."""
import re

import yaml

from . import clusters
from .content import CONTENT, PLACE

READ, ABLE = "read in full", "read in full, the tool can do it"
EXTRACT, EXTRACT_ABLE = "read through an extract", "read through an extract, the tool can do it"


def _open(name, folder):
    """A file that may be missing, or hold only comments."""
    path = folder / name
    try:
        data = (yaml.safe_load(path.read_text("utf-8")) if path.is_file() else None) or {}
    except yaml.YAMLError as err:
        raise SystemExit(f"{name} is not valid YAML: {err}") from None
    if not isinstance(data, dict) or set(data) - {"reports"}:
        raise SystemExit(f"{name} takes reports")
    return data.get("reports") or {}


def _parts(name, url, r, sectors):
    parts = [r.get(k) or {} for k in ("victims", "did", "can")] if isinstance(r, dict) and not set(r) - {"victims", "did", "can"} else []
    if not parts or not all(isinstance(p, dict) and all(isinstance(w, str) and w.strip() for w in p.values()) for p in parts):
        raise SystemExit(f"{name}: a report needs victims, did and can as lists of key and words: {url}")
    victims, did, can = parts
    if unknown := set(victims) - set(sectors):
        raise SystemExit(f"{name}: {url} names {', '.join(sorted(map(str, unknown)))}, which is not under sectors")
    if both := set(did) & set(can):
        raise SystemExit(f"{name}: {url} has {', '.join(sorted(both))} both as done and as possible")
    return {"victims": victims, "did": did, "can": can}


def load(sectors, folder=CONTENT):
    """{address: {group: {victims, did, can, extract}}}. The group is "" if the report is about one. An entry in my_readings.yaml replaces the shared one."""
    out = {}
    for name in ("readings.yaml", "my_readings.yaml"):
        for url, r in _open(name, folder).items():
            if not str(url).startswith("https://") or not isinstance(r, dict) or not isinstance(extract := r.get("extract", False), bool):
                raise SystemExit(f"{name}: a report needs its https address, and extract is true or false: {url}")
            r = {k: v for k, v in r.items() if k != "extract"}
            if "groups" in r and (set(r) != {"groups"} or not isinstance(r["groups"], dict) or not r["groups"]):
                raise SystemExit(f"{name}: if a report has groups, everything else it says stands under them: {url}")
            out[url] = {str(g): {**_parts(name, url, x, sectors), "extract": extract} for g, x in (r.get("groups") or {"": r}).items()}
    return out


def apply(row, known):
    """A report's row with what was read in it. What a person wrote about victims in landscape.yaml stays."""
    found = known.get(row["url"]) or {}
    r = found.get("") or next((found[g] for g in row.get("groups") or [] if g in found), None)
    if not r:
        return row
    by_hand = {k: "" for k, words in (row.get("victims") or {}).items() if not words}
    did, can = (EXTRACT, EXTRACT_ABLE) if r["extract"] else (READ, ABLE)
    return {**row, "ttps": {**r["did"], **r["can"]}, "how": {**dict.fromkeys(r["did"], did), **dict.fromkeys(r["can"], can)}, "victims": {**by_hand, **{k: w for k, w in r["victims"].items() if k != "any"}}}


def activity(folder=CONTENT):
    """{cluster number: {month, by, url}}, the latest month that any report gives."""
    out = {}
    for r in _open("activity.yaml", folder) or []:
        if not isinstance(r, dict) or set(r) != {"period", "source", "url", "last"} or not str(r["url"]).startswith("https://") or not all(PLACE.number.fullmatch(str(n)) and re.fullmatch(clusters.MONTH, str(m)) for n, m in r["last"].items()):
            raise SystemExit(f"activity.yaml: a report needs a period, source, https url, and last as a list of cluster number and month, such as \"2026-08\": {r}")
        for number, month in r["last"].items():
            if month > out.get(number, {}).get("month", ""):
                out[number] = {"month": month, "by": r["source"], "url": r["url"]}
    return dict(sorted(out.items()))
