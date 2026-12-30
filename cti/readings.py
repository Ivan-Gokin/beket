"""What reports say when somebody reads them in full, and when a group was last active. Both come from content/, and both beat the word rules."""
import re

import yaml

from . import clusters
from .content import CONTENT, PLACE

READ, ABLE = "read in full", "read in full, the tool can do it"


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


def load(sectors, folder=CONTENT):
    """{address: {victims, did, can}}. An entry in my_readings.yaml replaces the shared one."""
    out = {}
    for name in ("readings.yaml", "my_readings.yaml"):
        for url, r in _open(name, folder).items():
            parts = [r.get(k) or {} for k in ("victims", "did", "can")] if isinstance(r, dict) and not set(r) - {"victims", "did", "can"} else []
            if not str(url).startswith("https://") or not parts or not all(isinstance(p, dict) and all(isinstance(w, str) and w.strip() for w in p.values()) for p in parts):
                raise SystemExit(f"{name}: a report needs its https address, and victims, did and can as lists of key and words: {url}")
            victims, did, can = parts
            if unknown := set(victims) - set(sectors):
                raise SystemExit(f"{name}: {url} names {', '.join(sorted(map(str, unknown)))}, which is not under sectors")
            if both := set(did) & set(can):
                raise SystemExit(f"{name}: {url} has {', '.join(sorted(both))} both as done and as possible")
            out[url] = {"victims": victims, "did": did, "can": can}
    return out


def apply(row, known):
    """A report's row with what was read in it. What a person wrote about victims in landscape.yaml stays."""
    r = known.get(row["url"])
    if not r:
        return row
    by_hand = {k: "" for k, words in (row.get("victims") or {}).items() if not words}
    return {**row, "ttps": {**r["did"], **r["can"]}, "how": {**dict.fromkeys(r["did"], READ), **dict.fromkeys(r["can"], ABLE)}, "victims": {**by_hand, **{k: w for k, w in r["victims"].items() if k != "any"}}}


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
