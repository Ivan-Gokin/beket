"""One run: fetch, store the raw responses, then parse, extract and save tables."""
import base64
import gzip
import csv
import io
import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pyarrow as pa
import pyarrow.parquet as pq

from . import girs, knowledge, landscape, parse, relations, reports, sourced, team, topics, ttps
from .content import PLACE
from .extract import extract
from .fetch import FetchError, Response, fetch, host_allowed

log = logging.getLogger("cti")
LISTS = ("rss", "page")               # kinds that list articles
STATE_KEY = "state/state.json"
NUMBERS = 2             # how the requirements are numbered, see renumber()
TEASER = 300
RECENT = timedelta(days=14)          # older items are listed in the table but not analysed
FORGET = timedelta(days=200)         # drop items that left their feed this long ago
RAW_MOST = 90_000_000
ARTICLES_PER_SOURCE = 10             # the rest wait for the next run
PAGE_PAUSE = 10                      # seconds between requests to a watched site
EPSS_BATCH, EPSS_MAX = 80, 800
VALID_DAYS = {"ipv4": 30, "ipv6": 30, "url": 30, "domain": 60}   # hashes: 180

REFERENCE = {"groups": topics.KEY, "rules": knowledge.KEY}       # public lists kept as one file each, not collected bit by bit

TS, STRS = pa.timestamp("s", tz="UTC"), pa.list_(pa.string())
ITEMS = pa.schema([
    ("item_id", pa.string()), ("run_id", pa.string()), ("source_id", pa.string()),
    ("section", pa.string()), ("grade", pa.string()), ("collected_at", TS), ("published_at", TS),
    ("title", pa.string()), ("url", pa.string()), ("summary", pa.string()),
    ("text_from", pa.string()), ("cves", STRS), ("kev_cves", STRS), ("ttps", STRS), ("uacs", STRS),
    ("epss_max", pa.float64()), ("kev_due", pa.string()), ("ioc_count", pa.int64()),
    ("groups", STRS), ("topics", STRS), ("gir", pa.string()), ("links", STRS), ("via", STRS),      # reports it points to; where a person found it
    ("sectors", STRS)])         # types of organisation it speaks of
IOCS = pa.schema([
    ("type", pa.string()), ("value", pa.string()), ("status", pa.string()), ("flags", STRS),
    ("item_id", pa.string()), ("source_id", pa.string()), ("grade", pa.string()), ("url", pa.string()),
    ("run_id", pa.string()), ("first_seen", TS), ("valid_until", TS)])


# ---------- storage helpers ----------

def load_state(store):
    raw = store.get(STATE_KEY)
    state = json.loads(raw) if raw else {}
    for name in ("seen", "http", "kev", "health"):
        state.setdefault(name, {})
    return state


def save_state(store, state):
    store.put(STATE_KEY, json.dumps(state, separators=(",", ":"), sort_keys=True).encode())


def run_time(run_id):
    return datetime.strptime(run_id, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)


def _raw_key(source_id, run_id, kind):
    return f"raw/{run_time(run_id):%Y/%m/%d}/{run_id}/{source_id}.{kind}.jsonl"


def _save_raw(store, source_id, run_id, kind, records):
    """records: [(url, Response)]. Bodies are kept byte for byte, gzipped inside a JSON line. Never in a public store: they are other people's texts."""
    if store.public:
        return
    lines = [json.dumps({"source": source_id, "run": run_id, "kind": kind, "url": url, "status": r.status,
                         "content_type": r.headers.get("content-type", ""),
                         "body_gz_b64": base64.b64encode(gzip.compress(r.body, mtime=0)).decode()})
             for url, r in records]
    size = 0
    for n, line in enumerate(lines):
        size += len(line) + 1
        if size > RAW_MOST:         # GitHub refuses files over 100 MB, and one of them would block every later save
            log.warning("%s: %d of %d pages are not kept for replay, they are too large", source_id, len(lines) - n, len(lines))
            lines = lines[:n]
            break
    store.put(_raw_key(source_id, run_id, kind), "\n".join(lines).encode())


def _load_raw(store, source_id, run_id, kind):
    data = store.get(_raw_key(source_id, run_id, kind))
    if data is None:
        return []
    rows = (json.loads(line) for line in data.decode().splitlines())
    return [(r["url"], Response(r["status"], gzip.decompress(base64.b64decode(r["body_gz_b64"])))) for r in rows]


def _table_key(name, run_id):
    return f"{name}/year={run_id[:4]}/month={run_id[4:6]}/{run_id}.parquet"


def _save_table(store, name, run_id, rows, schema):
    buf = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(rows, schema=schema), buf, compression="zstd")
    store.put(_table_key(name, run_id), buf.getvalue())


def read_tables(store, name, after_run=""):
    """Rows from every run later than after_run."""
    months = {f"{name}/year={after_run[:4]}/month={after_run[4:6]}/"} if after_run else {f"{name}/"}
    if after_run:
        day, now = run_time(after_run), datetime.now(timezone.utc) + timedelta(days=31)
        while day < now:
            months.add(f"{name}/year={day:%Y}/month={day:%m}/")
            day += timedelta(days=28)
    rows = []
    for prefix in sorted(months):
        for key in store.list(prefix):
            if key.endswith(".parquet") and key.rsplit("/", 1)[1][:-8] > after_run:
                rows += pq.read_table(io.BytesIO(store.get(key)), partitioning=None).to_pylist()
    return rows


def shorten(store):
    """Cut the teasers in stored tables to what a public store may keep."""
    for key in store.list("items/"):
        if key.endswith(".parquet"):
            table = pq.read_table(io.BytesIO(store.get(key)), partitioning=None)
            rows = [{**r, "summary": (r["summary"] or "")[:TEASER]} for r in table.to_pylist()]
            buf = io.BytesIO()
            pq.write_table(pa.Table.from_pylist(rows, table.schema), buf, compression="zstd")
            store.put(key, buf.getvalue())


def renumber(store, state):
    """Before 30 December 2026 flaws were GIR-2 and threats from elsewhere GIR-3. Rows stored under the old numbers change once."""
    if state.get("numbers") == NUMBERS:
        return
    new = {"GIR-2": "GIR-3", "GIR-3": "GIR-2"}
    for key in store.list("items/"):
        if key.endswith(".parquet"):
            table = pq.read_table(io.BytesIO(store.get(key)), partitioning=None)
            if "gir" in table.column_names:
                rows = [{**r, "gir": new.get(r["gir"], r["gir"])} for r in table.to_pylist()]
                buf = io.BytesIO()
                pq.write_table(pa.Table.from_pylist(rows, table.schema), buf, compression="zstd")
                store.put(key, buf.getvalue())
    if links := store.get("brief/links.csv"):
        rows = list(csv.DictReader(io.StringIO(links.decode())))
        out = io.StringIO()
        write = csv.DictWriter(out, list(rows[0]) if rows else ["brief"], lineterminator="\n")
        write.writeheader()
        write.writerows({**r, "requirement": new.get(r["requirement"], r["requirement"])} for r in rows)
        store.put("brief/links.csv", out.getvalue().encode())
    state["numbers"] = NUMBERS
    save_state(store, state)       # at once: a second pass would change the rows back


# ---------- the run ----------

def run(store, client, sources, ignore, now=None, sleep=time.sleep):
    """Collect everything once. Returns (run_id, failures)."""
    now = (now or datetime.now(timezone.utc)).replace(microsecond=0)
    run_id = f"{now:%Y%m%dT%H%M%SZ}"
    state = load_state(store)
    renumber(store, state)
    active = [s for s in sources if s["kind"] != "epss"]

    here = {kind for kind, key in REFERENCE.items() if _intact(store.get(key))}        # otherwise ask for the whole list again

    def get(src):
        headers = dict(state["http"].get(src["id"], {})) if src["kind"] in LISTS or src["kind"] in here else {}
        try:
            return fetch(client, src["url"], headers, sleep=sleep)
        except FetchError as err:
            return err

    with ThreadPoolExecutor(8) as pool:
        answers = dict(zip((s["id"] for s in active), pool.map(get, active)))

    failures, feeds = {}, {}
    for src in active:
        sid, r = src["id"], answers[src["id"]]
        if isinstance(r, FetchError):
            failures[sid] = str(r)
            continue
        if r.status == 304:
            feeds[sid] = None
            continue
        if src["kind"] not in REFERENCE:
            _save_raw(store, sid, run_id, "feed", [(src["url"], r)])     # first, before any parsing
        try:
            feeds[sid] = _parse(src, r.body)
        except (ValueError, KeyError) as err:
            failures[sid] = str(err) if src["kind"] == "page" else f"could not read the response ({type(err).__name__})"
            continue
        state["http"][sid] = {h: r.headers[k] for h, k in
                              (("If-None-Match", "etag"), ("If-Modified-Since", "last-modified")) if k in r.headers}

    for src in active:
        if src["kind"] in REFERENCE and feeds.get(src["id"]):
            store.put(REFERENCE[src["kind"]], json.dumps(feeds[src["id"]], ensure_ascii=False).encode())
    fresh = {s["id"]: _new_items(state, s, feeds[s["id"]], run_id, now)
             for s in active if s["kind"] in LISTS and feeds.get(s["id"])}

    def get_articles(src):
        wanted = [i for i in fresh.get(src["id"], []) if i["recent"]]
        if src.get("article") not in ("page", "team"):
            return []
        got = []
        for item in wanted[:ARTICLES_PER_SOURCE]:
            sleep(PAGE_PAUSE if src["kind"] == "page" else 1)
            try:
                url, headers = _article_request(src, item["url"])
                got.append((item["url"], fetch(client, url, headers, hosts=src["hosts"], sleep=sleep,
                                               **({"most": team.BIGGEST} if src["article"] == "team" else {}))))
            except FetchError as err:
                log.warning("%s: article not read: %s", src["id"], err)
        return got

    with ThreadPoolExecutor(8) as pool:
        articles = dict(zip((s["id"] for s in active), pool.map(get_articles, active)))
    for sid, got in articles.items():
        if got:
            _save_raw(store, sid, run_id, "articles", got)
    for src in active:      # items over the cap stay unseen, so the next run picks them up
        if src.get("article") in ("page", "team") and src["id"] in fresh:
            over = {i["item_id"] for i in [i for i in fresh[src["id"]] if i["recent"]][ARTICLES_PER_SOURCE:]}
            fresh[src["id"]] = [i for i in fresh[src["id"]] if i["item_id"] not in over]
            if over:        # ask for the whole feed next time, even if it hasn't changed
                state["http"].pop(src["id"], None)

    epss_src = next((s for s in sources if s["kind"] == "epss"), None)

    def get_epss(cves):
        got = []
        for n in range(0, len(cves), EPSS_BATCH):
            try:
                got.append((epss_src["url"], fetch(client, f"{epss_src['url']}?cve={','.join(cves[n:n + EPSS_BATCH])}",
                                                   sleep=sleep)))
            except FetchError as err:
                failures["epss"] = str(err)
                break
        if got:
            _save_raw(store, "epss", run_id, "feed", got)
        return got

    waiting = reports.waiting(store, client, sleep)
    added = [r for r in waiting.values() if r["item_id"] not in state["seen"]]
    if added and not store.public:
        store.put(_raw_key("manual", run_id, "reports"), "\n".join(json.dumps(r) for r in added).encode())
    _build(store, state, active, feeds, fresh, articles, get_epss if epss_src else lambda c: [], ignore, run_id, now, added)
    if any(s.get("article") == "team" for s in active):
        rules = topics.load(store)
        land, techniques, links = landscape.Landscape(rules), team.Techniques(), relations.Links(rules)
        team.read_archive(store, state, client, sleep, run_id, now, (lambda r: team.digest(r, land, techniques, links)) if store.public else None)
        sourced.read(store, client, land, techniques, PLACE.hosts, sleep)
    _health(state, active, feeds, failures, now)
    save_state(store, state)
    for key in waiting:         # only now, so a crash above loses nothing
        store.delete(key)
    return run_id, failures


def replay(store, sources, ignore, run_id):
    """Rebuild one run's tables from its raw responses. Nothing is fetched."""
    now, state = run_time(run_id), load_state(store)
    active = [s for s in sources if s["kind"] != "epss"]
    feeds, fresh, articles = {}, {}, {}
    for src in active:
        raw = _load_raw(store, src["id"], run_id, "feed")
        if not raw:
            continue
        try:
            feeds[src["id"]] = _parse(src, raw[0][1].body)
        except (ValueError, KeyError):
            continue
        articles[src["id"]] = _load_raw(store, src["id"], run_id, "articles")
        if src["kind"] in LISTS:
            fresh[src["id"]] = _new_items(state, src, feeds[src["id"]], run_id, now)
    added = [json.loads(r) for r in (store.get(_raw_key("manual", run_id, "reports")) or b"").decode().splitlines()]
    if not feeds and not added:
        raise SystemExit(f"No raw data stored for run {run_id}")
    counts = _build(store, state, active, feeds, fresh, articles,
                    lambda c: _load_raw(store, "epss", run_id, "feed"), ignore, run_id, now, added)
    save_state(store, state)
    return counts


def _intact(raw):
    try:
        return bool(json.loads(raw or b""))
    except ValueError:
        return False


def _parse(src, body):
    if src["kind"] == "groups":
        return topics.parse_misp(body)
    if src["kind"] == "rules":
        return knowledge.parse_rules(body)
    if src["kind"] == "kev":
        return parse.parse_kev(body)
    return parse.items_of(src, body)


def _new_items(state, src, items, run_id, now):
    first_time = state["health"].get(src["id"], {}).get("since") in (None, now.isoformat())      # the same in a replay
    # On the first visit to a page, or after a redesign changed every address, undated articles are only noted as known.
    known = [s for i in items if (s := state["seen"].get(i["item_id"])) and s["run"] != run_id]
    baseline = src["kind"] == "page" and (first_time or not known)
    out, ids = [], set()
    for item in items:
        seen = state["seen"].get(item["item_id"])
        if seen:
            seen["last"] = max(seen["last"], run_id)
        if item["item_id"] in ids or (seen and seen["run"] != run_id):
            continue
        ids.add(item["item_id"])
        when = item["published_at"]
        if baseline and not when:
            state["seen"][item["item_id"]] = {"run": run_id, "last": run_id}
            continue
        item["recent"] = (now - RECENT <= when) if when else not first_time
        out.append(item)
    # Newest first, whatever order the feed uses.
    return sorted(out, key=lambda i: i["published_at"] or now, reverse=True)


def _article_request(src, url):
    if src["article"] == "team":
        number = url.rstrip("/").rsplit("/", 1)[-1]
        if not number.isdigit():
            raise FetchError("unexpected article link")
        return PLACE.article.format(number), {"Accept": "application/json"}
    return url.replace("http://", "https://", 1), {}


def _article_text(src, body):
    if src["article"] == "team":
        return parse.team_text(body)
    return parse.html_to_text(body.decode("utf-8", "replace"), page=True)


def _build(store, state, active, feeds, fresh, articles, get_epss, ignore, run_id, now, added=()):
    items, iocs, attacks, rules = [], [], [], topics.load(store)
    land, linked, needs = landscape.Landscape(rules), relations.Links(rules), girs.Requirements()

    def requirement(url, title, text, section, found):
        official = host_allowed(url, PLACE.hosts) and land.read(title, text, True) is not None
        return needs.assign(title, text, section, official or land.at_home(title, text), sum(i["status"] != "mention" for i in found["iocs"]), len(found["ttps"]))
    report_hosts = [h for s in active if s.get("section") in ("alerts", "research") for h in s["hosts"]]

    def keep_iocs(found, item_id, source_id, grade, url):
        for i in found["iocs"]:
            days = VALID_DAYS.get(i["type"], 180)
            iocs.append({**i, "item_id": item_id, "source_id": source_id, "grade": grade, "url": url,
                         "run_id": run_id, "first_seen": now, "valid_until": now + timedelta(days=days)})

    def suggest(text, url):
        for number, group in rules.aliases_to_check(text):
            state.setdefault("aliases", {}).setdefault(number, {"group": group, "url": url, "run": run_id})

    techniques = team.Techniques()

    def attack(url, title, text, when, source_id):
        if not host_allowed(url, PLACE.hosts) and (seen := land.read(title, text, False)):        # the national team has its own table
            attacks.append({"id": parse.item_id(url), "date": (when or now).date().isoformat(), "source": source_id, "url": url, "title": title,
                            "groups": seen[0], "tools": seen[1], "run": run_id, "possible": linked.possible(text), "sectors": knowledge.sectors_in(title, text), "ttps": ttps.of_text(title, text, techniques) if len(seen[0]) == 1 else {}, "victims": sourced.victims_in(title, text) if len(seen[0]) == 1 else {}})

    for r in added:
        text = reports.text_of(r)
        found = extract(f"{r['title']}\n{text}", ignore, r["hosts"])
        keep_iocs(found, r["item_id"], r["source_id"], r["grade"], r["url"])
        about = rules.about(r["title"], text)
        suggest(text, r["url"])
        attack(r["url"], r["title"], text, datetime.fromisoformat(r["published_at"]) if r["published_at"] else None, r["source_id"])
        items.append({**{k: r[k] for k in ("item_id", "source_id", "grade", "title", "url", "links", "via")},
                      **{k: found[k] for k in ("cves", "ttps", "uacs")}, "groups": about[0], "topics": about[1], "sectors": knowledge.sectors_in(r["title"], text),
                      "gir": requirement(r["url"], r["title"], text, "manual", found), "run_id": run_id, "collected_at": now, "section": "manual", "summary": text[:600], "text_from": r["reader"],
                      "published_at": datetime.fromisoformat(r["published_at"]) if r["published_at"] else None,
                      "ioc_count": sum(i["status"] != "mention" for i in found["iocs"])})
        state["seen"][r["item_id"]] = {"run": run_id, "last": run_id}
    by_hand = {r["item_id"] for r in added}

    for src in active:
        sid = src["id"]
        base = {"run_id": run_id, "source_id": sid, "grade": src["grade"], "collected_at": now}
        if src["kind"] == "kev":
            for cve, v in (feeds.get(sid) or {}).items():
                known = state["kev"].get(cve)
                state["kev"][cve] = {"due": v["due"], "run": known["run"] if known else run_id}
                if state["kev"][cve]["run"] == run_id:
                    items.append({**base, "item_id": f"kev:{cve}", "section": "kev", "title": v["title"],
                                  "published_at": datetime.fromisoformat(v["added"]).replace(tzinfo=timezone.utc),
                                  "url": v["notice"] or f"https://www.cve.org/CVERecord?id={cve}", "summary": parse.CHECK_FIRST if v["check"] else "", "text_from": "feed",
                                  "cves": [cve], "ttps": [], "uacs": [], "groups": [], "topics": [], "sectors": [],
                                  "gir": needs.assign(f"{cve} {v['title']}", "", "kev", False), "kev_due": v["due"], "ioc_count": 0})
            continue
        pages = dict(articles.get(sid) or [])
        for item in fresh.get(sid, []):
            if item["item_id"] in by_hand:
                continue
            text, text_from, links = item["text"], "feed", item["links"]
            if item["url"] in pages:
                try:
                    page = _article_text(src, pages[item["url"]].body)
                    if not item["published_at"] and src["article"] == "page":
                        item["published_at"] = parse.describe(pages[item["url"]].body)[1]
                    if len(page) > len(text):
                        text, text_from = page, "article"
                        if src["article"] == "page":
                            links = parse.links(pages[item["url"]].body.decode("utf-8", "replace"), item["url"], page=True)
                except (ValueError, KeyError):
                    log.warning("%s: article format not recognised", sid)
            about, gir = ([], []), None
            if item["recent"]:
                found, about = extract(f"{item['title']}\n{text}", ignore, src["hosts"]), rules.about(item["title"], text)
                suggest(text, item["url"])
                if src["section"] != "social":
                    gir = requirement(item["url"], item["title"], text, src["section"], found)
                if src["section"] in ("alerts", "research"):       # news only repeats them
                    attack(item["url"], item["title"], text, item["published_at"], sid)
            else:
                found, text_from = {"cves": [], "ttps": [], "uacs": [], "iocs": []}, "not analysed"
            keep_iocs(found, item["item_id"], sid, src["grade"], item["url"])
            if src["section"] != "social":      # an article links to many things; keep only known publishers of reports
                links = [u for u in links if host_allowed(u, report_hosts)]
            items.append({**base, **{k: item[k] for k in ("item_id", "published_at", "title", "url", "summary")},
                          **{k: found[k] for k in ("cves", "ttps", "uacs")}, "section": src["section"], "groups": about[0], "topics": about[1], "sectors": knowledge.sectors_in(item["title"], text) if item["recent"] else [], "gir": gir,
                          "text_from": text_from, "links": links[:30], "via": [], "ioc_count": sum(i["status"] != "mention" for i in found["iocs"])})
            state["seen"][item["item_id"]] = {"run": run_id, "last": run_id}

    wanted = sorted({c for i in items for c in i["cves"] if (i["published_at"] or now) >= now - RECENT}, reverse=True)
    if store.public:
        for i in items:         # a teaser, not the article
            i["summary"] = i["summary"][:TEASER]
    epss = {}
    for _, r in get_epss(wanted[:EPSS_MAX]):
        try:
            epss.update(parse.parse_epss(r.body))
        except (ValueError, KeyError):
            log.warning("epss: response not recognised")
    for i in items:
        i["kev_cves"] = [c for c in i["cves"] if c in state["kev"]]
        i["epss_max"] = max((epss[c] for c in i["cves"] if c in epss), default=None)

    _save_table(store, "items", run_id, items, ITEMS)
    _save_table(store, "iocs", run_id, iocs, IOCS)
    landscape.add(store, attacks)
    return len(items), len(iocs)


def _health(state, active, feeds, failures, now):
    stamp = now.isoformat()
    for src in active:
        h = state["health"].setdefault(src["id"], {"fails": 0, "since": stamp})
        if src["id"] in failures:
            h["fails"] += 1
            h["error"] = failures[src["id"]]
            continue
        h.update(fails=0, last_ok=stamp)
        h.pop("error", None)
        got = feeds.get(src["id"])
        if got and src["kind"] in LISTS:
            dates = [i["published_at"] for i in got if i["published_at"] and i["published_at"] <= now]
        elif got and src["kind"] == "kev":
            dates = [datetime.fromisoformat(v["added"]).replace(tzinfo=timezone.utc) for v in got.values()]
        else:
            dates = []
        if dates:
            h["newest"] = max(dates).isoformat()
    ids = {s["id"] for s in active}         # forget sources that were removed or switched off
    for part in ("health", "http"):
        state[part] = {k: v for k, v in state[part].items() if k in ids}
    cutoff = f"{now - FORGET:%Y%m%dT%H%M%SZ}"
    state["aliases"] = {k: v for k, v in state.get("aliases", {}).items() if v["run"] >= cutoff}
    state["seen"] = {k: v for k, v in state["seen"].items() if v["last"] >= cutoff}
