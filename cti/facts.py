"""One file of facts that other projects can build from: which groups there are, and which reports say what about them. No advice, no judgement of risk, no report texts.

facts.json is a promise to its readers. Fields may be added; if one changes its meaning or goes away, SCHEMA goes up."""
import json

from .content import PLACE
from .landscape import _seen
from .readings import apply
from .relations import SAME
from .ttps import QUOTED

KEY, SCHEMA = "facts.json", 1


def build(land, rows, described, directory, links, now):
    """described: the national team's reports with their facts. directory: from topics.py, every group with all its names. links: how the numbers belong to the groups."""
    more, reports = {r["url"]: r for r in described}, {}
    for r in rows:              # one entry an address, whoever told us about it
        e = reports.setdefault(r["url"], {"url": r["url"], "date": r["date"], "seen": _seen(r), "title": "", "source": r["source"], "official": False, "numbers": [], "groups": [], "sectors": [], "tools": [], "techniques": {}, "cves": []})
        e["seen"], e["title"] = max(e["seen"], _seen(r)), e["title"] or r["title"]
        for field, values in (("groups", r["groups"]), ("sectors", r.get("sectors") or []), ("tools", r["tools"] if len(r["groups"]) < 2 else [])):
            e[field] = sorted({*e[field], *values}, key=str.casefold)
        e["techniques"].update({t: (r.get("how") or {}).get(t) or ("found by words" if words else "stated") for t, words in (r.get("ttps") or {}).items()})
    for url, r in more.items():
        if url in reports:
            line = (r.get("facts") or {}).get("line") or {}
            reports[url].update(official=True, title=r["title"], source=PLACE.team, cves=sorted(r["cves"]), numbers=[PLACE.report_name.format(n) for n in dict.fromkeys(PLACE.report.findall(r["title"]))])
            reports[url]["techniques"] = reports[url]["techniques"] or apply({"url": url}, land.read_in_full).get("how") or {t: "found by words" for t, _ in QUOTED.findall(line.get("ttp_evidence") or "")}
    names, groups = {g["name"]: g["also"] for g in directory}, []
    ties = {r["from"]: r for r in links.shown if r["link"] in SAME}
    for g in land.table(rows, now):
        ids = [g["group"], *g["numbers"]]
        who = {"who": g["service"], "sure": g["words"] or g["sure"], "by": g["by"], "url": g["url"], "rating": g["rating"], "confirmed": g["confirmed"]} if g["service"] else None
        numbers = sorted({n for n in ids if PLACE.number.fullmatch(n)})
        groups.append({"name": g["group"], "clusters": numbers, "ties": {n: {k: ties[n][k] for k in ("link", "rating", "by", "date", "url", "confirmed")} for n in numbers if n in ties}, "also": [n for n in names.get(g["group"], ()) if not PLACE.number.fullmatch(n)],
                       "family": g["family"], "attribution": who, "aim": g["aim"], "sectors": g["hits"], "victims": {k: v["url"] for k, v in g["victims"].items()}, "ways": g["ways"], "first": g["first"], "seen": g["seen"], "reviewed": g["reviewed"]})
    return {"schema": SCHEMA, "made": now.date().isoformat(), "country": PLACE.code, "sectors": land.sectors, "families": land.clusters.families, "activity": land.activity,
            "groups": sorted(groups, key=lambda g: g["name"].casefold()), "reports": sorted(reports.values(), key=lambda r: (r["date"], r["url"]), reverse=True)}


def text(facts):
    """One line an entry, so that the history of the file shows what changed."""
    lists = {"groups", "reports"}
    head = ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in facts.items() if k not in lists)
    body = ",\n".join(f"{json.dumps(k)}: [\n" + ",\n".join(json.dumps(x, ensure_ascii=False) for x in facts[k]) + "\n]" for k in ("groups", "reports"))
    return "{\n" + head + ",\n" + body + "\n}\n"
