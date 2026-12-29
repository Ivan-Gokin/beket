"""What the weekly bulletin is written from: the week's original reports by requirement, the flaws of the products it covers, and what still has to be looked up.

Fixed rules, no AI. The text itself is written by a person or by an AI after skills/cti-bulletin/references/format.md. It needs the stored data and nothing else, so it can be made at any time."""
import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone

from . import bulletin, parse
from .brief import judge
from .content import read
from .fetch import FetchError, fetch, host_allowed
from .girs import ATTACKED, EXPLOIT, FLAW
from .parse import item_id
from .pipeline import read_tables

RECORD = "https://raw.githubusercontent.com/CVEProject/cvelistV5/main/cves/{year}/{thousand}xxx/{cve}.json"
DAYS, CONTROLS, FLAWS, REPORTS, NEWS, HIGH = 7, 8, 60, 60, 40, 0.5


def controls(techniques, table):
    """The controls that most of a report's techniques share, the most frequent first: ["SI-4 System Monitoring", ...]."""
    count = Counter(c for t in techniques for c in table["techniques"].get(t) or table["techniques"].get(t.split(".")[0], []))
    return [f"{c} {table['names'][c]}" for c, _n in sorted(count.items(), key=lambda x: (-x[1], x[0]))[:CONTROLS]]


def fixed(record):
    """What a CVE record says about versions: (affected lines, versions with a fix). Often there is no fix in it; then the vendor's page must be read."""
    lines, fixes = [], []
    for a in record["containers"]["cna"].get("affected") or []:
        name = " ".join(x for x in (a.get("vendor"), a.get("product")) if x and x != "n/a")
        for v in a.get("versions") or []:
            start = "" if v.get("version") in (None, "0", "*", "n/a", "unspecified", "-") else f"from {v['version']} "
            if v.get("status") == "affected" and v.get("lessThan") not in (None, "*"):
                lines.append(f"{name}: {start}before {v['lessThan']}")
                fixes.append(v["lessThan"])
            elif v.get("status") == "affected" and v.get("lessThanOrEqual") not in (None, "*"):
                lines.append(f"{name}: {start}up to {v['lessThanOrEqual']}")
            elif v.get("status") == "affected" and v.get("version") not in (None, "0", "*", "n/a", "unspecified", "-"):
                lines.append(f"{name}: {v['version']}")
            fixes += [c["at"] for c in v.get("changes") or [] if c.get("status") == "unaffected" and c.get("at")]
    return list(dict.fromkeys(lines))[:12], list(dict.fromkeys(fixes))[:12]


def look_up(client, cve):
    year, number = cve.split("-")[1:]
    try:
        record = json.loads(fetch(client, RECORD.format(year=year, thousand=int(number) // 1000, cve=cve)).body)
        affected, fixes = fixed(record)
        links = [r["url"] for r in record["containers"]["cna"].get("references") or []][:5]
        return {"published": record["cveMetadata"].get("datePublished", "")[:10], "affected": affected, "fixed": fixes, "references": links}
    except (FetchError, ValueError, KeyError, TypeError, AttributeError) as err:
        return {"error": f"the CVE record wasn't read: {type(err).__name__}"}


def exploited(client, sources, known, since):
    """Flaws added to the list of exploited ones after the last collection. If the list can't be read, what is stored has to do."""
    found = {}
    for s in sources if client else ():
        if s["kind"] == "kev":
            try:
                for cve, v in parse.parse_kev(fetch(client, s["url"]).body).items():
                    if v["added"] >= since and f"kev:{cve}" not in known:
                        found[f"kev:{cve}"] = {"item_id": f"kev:{cve}", "section": "kev", "source_id": s["id"], "grade": s["grade"], "title": v["title"], "url": v["notice"] or f"https://www.cve.org/CVERecord?id={cve}", "summary": "", "cves": [cve], "kev_cves": [cve],
                                               "ttps": [], "groups": [], "topics": [], "links": [], "ioc_count": 0, "epss_max": None, "published_at": datetime.fromisoformat(v["added"]).replace(tzinfo=timezone.utc)}
            except (FetchError, ValueError, KeyError):
                pass
    return found


def build(store, now, needs, sources, client=None):
    """The material as plain data. News sites are never a source here: they stand apart, with the originals they link to."""
    since = (now - timedelta(days=DAYS)).date()         # whole days: many dates come without a time
    items = {i["item_id"]: i for i in read_tables(store, "items", f"{now - timedelta(days=DAYS + 1):%Y%m%dT%H%M%SZ}") if i["section"] == "manual" or i["published_at"] and i["published_at"].date() >= since}
    items.update(exploited(client, sources, items, since.isoformat()))
    judge(items, needs)
    names = {s["id"]: s.get("name") or s["id"] for s in sources}
    table = read("nist.yaml", needs.folder) if (needs.folder / "nist.yaml").is_file() else {"techniques": {}, "names": {}}
    told = bulletin.covered(needs.folder)
    day = lambda i: f"{i['published_at']:%Y-%m-%d}" if i["published_at"] else ""
    original = {k: i for k, i in items.items() if i["section"] not in ("news", "social")}
    spread = Counter(item_id(u) for i in items.values() if i["section"] in ("news", "social") for u in i.get("links") or [])

    def report(i):
        return {"title": i["title"], "url": i["url"], "source": names.get(i["source_id"], i["source_id"]), "grade": i["grade"], "published": day(i), "teaser": i["summary"], "groups": i["groups"], "cves": i["cves"],
                "techniques": i["ttps"], "controls": controls(i["ttps"], table), "iocs": i["ioc_count"], "exploit": bool(EXPLOIT.search(f"{i['title']} {i['summary']}")), "retold": spread[i["item_id"]], "in_bulletin": told.get(i["url"], "")}

    rank = lambda i: (bool(i.get("topics")), spread[i["item_id"]], i["ioc_count"], day(i))
    reports = {g["id"]: [report(i) for i in sorted((i for i in original.values() if i["section"] != "kev" and i.get("gir") == g["id"]), key=rank, reverse=True)][:REPORTS] for g in needs.girs}

    flaws, others = {}, []
    for i in items.values():
        if i["section"] == "social" or not i["cves"]:
            continue
        about = f"{i['title']} {i['summary']}"
        why = [w for w, yes in (("in KEV", i["section"] == "kev" or bool(i["kev_cves"])), ("public exploit", EXPLOIT.search(about)), ("EPSS", (i["epss_max"] or 0) >= HIGH)) if yes]
        if not why or i["section"] != "kev" and not FLAW.search(i["title"]):
            continue
        if not needs.counts(i["title"]):
            others += [i["title"]] if i["section"] == "kev" else []
            continue
        for cve in i["cves"] if len(i["cves"]) < 4 else []:         # a roundup names many
            f = flaws.setdefault(cve, {"cve": cve, "type": needs.product(i["title"]), "title": "", "why": [], "kev_added": "", "epss": None, "notice": "", "news": [], "in_bulletin": told.get(cve, "")})
            f["why"] = sorted({*f["why"], *why})
            f["epss"] = max(f["epss"] or 0, i["epss_max"] or 0) or None
            if i["section"] == "kev":
                f.update(title=i["title"], kev_added=day(i), notice=i["url"])
            elif i["section"] == "news":
                f["news"].append(i["url"])
            else:
                f["notice"] = f["notice"] or i["url"]
            f["title"] = f["title"] or i["title"]
    order = [name for name, _pattern in needs.watched]
    flaws = sorted(flaws.values(), key=lambda f: ("in KEV" not in f["why"], order.index(f["type"]) if f["type"] in order else -1, f["cve"]))[:FLAWS]
    for f in flaws if client else ():
        f.update(look_up(client, f["cve"]))

    # A news title often says that a product is attacked before any list or CVE number does
    unlisted = [{"type": needs.product(i["title"]), "title": i["title"], "url": i["url"], "published": day(i)} for i in sorted(items.values(), key=day, reverse=True)
                if i["section"] == "news" and not {f["cve"] for f in flaws} & set(i["cves"]) and needs.counts(i["title"]) and ATTACKED.search(i["title"])]
    known = [h for s in sources if s.get("section") in ("alerts", "research") for h in s["hosts"]]
    news = []
    for i in sorted((i for i in items.values() if i["section"] == "news"), key=rank, reverse=True):
        links = [u for u in i.get("links") or [] if host_allowed(u, known)]
        if (i.get("gir") or i.get("topics")) and not any(item_id(u) in original for u in links):
            news.append({"title": i["title"], "url": i["url"], "published": day(i), "requirement": i.get("gir") or "", "original": links[:5]})
    return {"from": since.isoformat(), "to": f"{now:%Y-%m-%d}",
            "types": needs.bulletin, "requirements": [{k: g.get(k, "") for k in ("id", "name", "question", "decision")} for g in needs.girs], "reports": reports, "flaws": flaws,
            "flaws_to_look_up": unlisted[:NEWS], "exploited_elsewhere": sorted(set(others)), "only_in_the_news": news[:NEWS]}
