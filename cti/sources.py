"""The source list: loading, validating, and checking a new source before it is added.

content/sources.yaml     the shared list, updated from the original repo
content/my_sources.yaml  yours: sources you added, and changes to shared ones
"""
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from statistics import median
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import yaml
from bs4 import BeautifulSoup

from . import parse
from .content import CONTENT, PLACE, WORDS
from .extract import extract
from .fetch import HOST, FetchError, address_problem, fetch, host_allowed

SECTIONS = ("alerts", "research", "news", "social")
ARTICLE = ("feed", "page", "team", "none", "post")
FIELDS = {"id", "kind", "section", "article", "hosts", "grade", "max_quiet", "checked", "url", "why", "enabled", "only", "name", "home"}
CHANGEABLE = {"id", "name", "home", "section", "article", "only", "grade", "max_quiet", "enabled", "why"}
ID = re.compile(r"[a-z][a-z0-9_]{1,29}")

MIN_ITEMS = 3
SAMPLE = 20                 # newest items looked at
FULL_TEXT = 1500            # characters; less than this is a teaser, not a report
STALE, DEAD = 90, 365       # days without a new item: warning, refusal
BUSY = 15                   # items a day
ON_TOPIC = 0.3
LINKED = 0.3                # share of an account's posts that should point to something
MASTODON = re.compile(r"/@([A-Za-z0-9_.-]+?)(?:@([A-Za-z0-9.-]+))?(?:\.rss)?/?")
TOPIC = WORDS("security")


# ---------- loading ----------

def load_config(folder=CONTENT):
    """Return (sources, ignored hosts). Stops with every mistake listed if the files are wrong."""
    shared, mine = _read(folder / "sources.yaml"), _read(folder / "my_sources.yaml")
    problems = validate(shared, mine)
    if problems:
        raise SystemExit("The source list has mistakes:\n" + "\n".join(f"  {p}" for p in problems))
    ignore = frozenset().union(*(_hosts(folder / n) for n in ("ignore_hosts.txt", "my_ignore_hosts.txt")))
    return merge(shared, mine), ignore


def news_hosts(folder=CONTENT):
    """Sites that retell others, those switched off included: a bulletin may not cite them."""
    return [h for s in (*_read(folder / "sources.yaml"), *_read(folder / "my_sources.yaml")) if s.get("section") == "news" for h in s.get("hosts") or []]


def _read(path):
    if not path.is_file():
        return []
    try:
        data = yaml.safe_load(path.read_text("utf-8")) or []
    except yaml.YAMLError as err:
        raise SystemExit(f"{path.name} is not valid YAML: {err}") from None
    if not isinstance(data, list) or not all(isinstance(s, dict) for s in data):
        raise SystemExit(f"{path.name} must be a list of sources")
    return data


def _hosts(path):
    lines = path.read_text("utf-8").splitlines() if path.is_file() else []
    return {x.strip().lower() for x in lines if x.strip() and not x.strip().startswith("#")}


def merge(shared, mine):
    """Yours wins, so an update of the shared list can never break or duplicate your own sources."""
    added = [s for s in mine if "url" in s]
    changes = {s["id"]: s for s in mine if "url" not in s}
    ids, urls = {s["id"] for s in added}, {_same(s["url"]) for s in added}
    kept = [{**s, **changes.get(s["id"], {})} for s in shared if s["id"] not in ids and _same(s["url"]) not in urls]
    return [s for s in kept + added if s.get("enabled", True)]


def _same(url):
    p = urlsplit(url)
    return (p.hostname or "").removeprefix("www."), p.path.rstrip("/"), p.query


# ---------- validating the files, without the network ----------

def validate(shared, mine):
    problems = []
    for name, rows in (("sources.yaml", shared), ("my_sources.yaml", mine)):
        for what, values in (("id", [s.get("id") for s in rows]), ("address", [_same(str(s["url"])) for s in rows if "url" in s])):
            problems += [f"{name}: the same {what} appears twice: {v if what == 'id' else '/'.join(v[:2])}"
                         for v, n in Counter(values).items() if n > 1]
        for s in rows:
            where = f"{name}, {s.get('id', '(no id)')}"
            change = name == "my_sources.yaml" and "url" not in s
            problems += [f"{where}: {p}" for p in (_check_change(s) if change else _check_entry(s))]
            if name == "my_sources.yaml" and not change:
                if not s.get("checked"):
                    problems.append(f"{where}: not checked yet. Add it with: python -m cti add-source")
                if not str(s.get("why") or "").strip():
                    problems.append(f"{where}: say in \"why\" what this source gives you")
    return problems


def _check_change(s):
    if extra := set(s) - CHANGEABLE:
        yield f"without a url this only changes a shared source, and {', '.join(sorted(extra))} can't be changed that way"
    yield from _check_values(s)


def _check_entry(s):
    kind = s.get("kind")
    needed = {"id", "kind", "url", "grade"} | ({"max_quiet"} if kind not in ("epss", "groups", "rules") else set()) \
        | ({"section", "article", "hosts"} if kind in ("rss", "page") else set()) | ({"only"} if kind == "page" else set())
    if missing := needed - set(s):
        yield f"missing {', '.join(sorted(missing))}"
    if extra := set(s) - FIELDS:
        yield f"unknown field {', '.join(sorted(map(str, extra)))}"
    if kind not in ("rss", "page", "kev", "epss", "groups", "rules"):
        yield "kind must be rss, page, kev, epss, groups or rules"
    if "url" in s and (bad := address_problem(str(s["url"]))):
        yield bad
    hosts = s.get("hosts", [])
    if not isinstance(hosts, list) or (kind in ("rss", "page") and not hosts) or not all(HOST.fullmatch(str(h)) for h in hosts):
        yield "hosts must be a list of plain host names, such as [example.com]"
    yield from _check_values(s)


def _check_values(s):
    if not ID.fullmatch(str(s.get("id", ""))):
        yield "id must be 2 to 30 lowercase letters, digits or _, starting with a letter"
    if "section" in s and s["section"] not in SECTIONS:
        yield f"section must be one of {', '.join(SECTIONS)}"
    if "article" in s and s["article"] not in ARTICLE:
        yield f"article must be one of {', '.join(ARTICLE)}"
    if "grade" in s and s["grade"] not in tuple("ABCDEF"):
        yield "grade must be a letter from A to F"
    if "max_quiet" in s and not (type(s["max_quiet"]) is int and 1 <= s["max_quiet"] <= 400):
        yield "max_quiet must be a number of days from 1 to 400"
    if "name" in s and not (isinstance(s["name"], str) and s["name"].strip()):
        yield "name must be a text"
    if "home" in s and (bad := address_problem(str(s["home"]))):
        yield f"home: {bad}"
    if "only" in s and not re.fullmatch(r"/[\w./-]+", str(s["only"])):
        yield "only must be part of an address path, such as /research/"
    if "enabled" in s and type(s["enabled"]) is not bool:
        yield "enabled must be true or false"
    if s.get("checked") and (type(s["checked"]) is not date or s["checked"] > date.today() + timedelta(days=1)):
        yield "checked must be a date such as 2026-12-24, not in the future"


# ---------- checking a new source on the live site ----------

def inspect(client, url, existing, ignore=frozenset(), why="", sid=None, section="research", article=None, only="",
            now=None, sleep=None):
    """Look at a feed the way a careful person would.

    Returns (entry or None, results). A result is (level, text), and level is "stop", "warn" or "ok".
    With any "stop" there is no entry.
    """
    now = now or datetime.now(timezone.utc)
    opts = {"sleep": sleep} if sleep else {}
    out = []

    def say(level, text):
        out.append((level, text))
        return None, out

    if not why.strip():
        return say("stop", "Say why you want this source. One line is enough")
    if bad := address_problem(url):
        return say("stop", bad[0].upper() + bad[1:])
    if host_allowed(url, ["linkedin.com", "lnkd.in"]):
        return say("stop", "LinkedIn has no feeds and its terms forbid collecting it with software. "
                           "Add single reports you find there with: python -m cti add-report")
    account = MASTODON.fullmatch(urlsplit(url).path)
    if account:             # an account seen from another server lives at @name@home.server
        url = f"https://{(account[2] or urlsplit(url).hostname).lower()}/@{account[1]}.rss"
        section, article = "social", "post"
        if bad := address_problem(url):
            return say("stop", bad[0].upper() + bad[1:])
    try:
        kind, url, items = _find_items(client, url, only, opts)
    except (FetchError, ValueError) as err:
        return say("stop", f"Nothing to follow there: {err}")
    if bad := address_problem(url):
        return say("stop", bad[0].upper() + bad[1:])
    if twin := next((s for s in existing if _same(s["url"]) == _same(url)), None):
        return say("stop", f"Already on the list as {twin['id']}")
    if len(items) < MIN_ITEMS:
        return say("stop", f"Only {len(items)} items with links, too few to judge")
    say("ok", f"Feed found: {len(items)} items" if kind == "rss" else f"No feed used. The page lists {len(items)} articles and will be watched")
    if kind == "page" and not _robots_allow(client, [url, items[0]["url"]], opts):
        return say("stop", "The site's robots.txt asks programs not to read these pages")

    # Dates
    dated = sorted((i["published_at"] for i in items if i["published_at"]), reverse=True)
    past = [d for d in dated if d <= now + timedelta(days=1)]
    max_quiet = 90
    if len(past) < len(items) * 0.8 and kind == "rss":
        return say("stop", f"Only {len(past)} of {len(items)} items have a usable date, so new items can't be told from old ones")
    if len(past) < len(items):
        say("ok", f"{len(items) - len(past)} have no date. Those there on the first run are only noted, and later ones are listed")
    if len(past) >= MIN_ITEMS:
        quiet = (now - past[0]).days
        if quiet > DEAD:
            return say("stop", f"Nothing new for {quiet} days, so it looks abandoned")
        say("warn" if quiet > STALE else "ok", f"Newest item: {past[0]:%d %B %Y}")
        recent = [d for d in past if past[0] - d <= timedelta(days=14)]        # pinned old posts would hide a busy account
        rate = len(recent) / max((past[0] - recent[-1]).total_seconds() / 86400, 0.5)
        if rate > BUSY:
            say("warn", f"About {rate:.0f} items a day, which can drown the rest of the list")
        gaps = sorted((a - b).total_seconds() / 86400 for a, b in zip(past, past[1:]))
        max_quiet = min(180, max(7, quiet + 7, round(3 * gaps[int(len(gaps) * 0.9)])))

    # Links
    found = Counter((urlsplit(i["url"]).hostname or "").removeprefix("www.") for i in items)
    host, count = found.most_common(1)[0]
    if count < len(items) * 0.8:
        say("warn", f"Links lead to {len(found)} different sites, so this looks like a collection of other people's articles")
    if not HOST.fullmatch(host):
        return say("stop", "The articles have no usable web address")

    # Overlap with what is already collected
    ids = {i["item_id"] for i in items}
    for s in existing:
        if account or s["kind"] not in ("rss", "page") or not any(host_allowed(f"https://{h}/", s["hosts"]) for h in found):
            continue
        try:
            theirs = {i["item_id"] for i in parse.items_of(s, fetch(client, s["url"], **opts).body)}
        except (FetchError, ValueError):
            say("warn", f"Could not compare with {s['id']}, which has the same site")
            continue
        share = len(ids & theirs) / len(ids)
        if share >= 0.5:
            return say("stop", f"{share:.0%} of its items already come from {s['id']}")
        say("warn" if share else "ok", f"Same site as {s['id']}, {share:.0%} of the items in common")

    # Contents
    sample = sorted((i for i in items if i["published_at"]), key=lambda i: i["published_at"], reverse=True)[:SAMPLE] or items[:SAMPLE]
    on_topic = sum(bool(TOPIC.search(f"{i['title']}\n{i['text']}")) for i in sample) / len(sample)
    say("ok" if on_topic >= ON_TOPIC else "warn", f"{on_topic:.0%} of the newest {len(sample)} items mention security topics")
    texts = [i["text"] for i in sample]
    if article is None:
        article = "feed" if median(map(len, texts)) >= FULL_TEXT else "none"
        if article == "none":
            page = _read_article(client, sample[0]["url"], host, opts)
            if len(page) >= FULL_TEXT:
                article, texts = "page", texts + [page]
            else:
                say("warn", "Only titles and summaries can be read, so expect few IOCs")
    say("ok", {"feed": "The feed carries the full text", "page": "Each new article will be opened and read",
               "none": "Titles and summaries only", "team": PLACE.about,
               "post": "A Mastodon account: posts are matched to the reports they link to"}[article])
    if account:
        linked = sum(bool(i["links"]) for i in sample) / len(sample)
        say("ok" if linked >= LINKED else "warn", f"{linked:.0%} of the newest {len(sample)} posts link to another site")
    got = [extract(t, ignore, [host]) for t in texts]
    iocs = {(i["type"], i["value"]) for g in got for i in g["iocs"] if i["status"] != "mention"}
    say("ok", f"In the sample: {len({c for g in got for c in g['cves']})} CVEs, {len({t for g in got for t in g['ttps']})} ATT&CK IDs, "
              f"{len(iocs)} IOCs")

    name = f"m-{account[1].lower()}.social" if account else host
    entry = {"id": sid or _make_id(name, {s["id"] for s in existing}), "kind": kind, "section": section, "article": article,
             **({"only": only} if only else {}), "hosts": [host], "grade": "F", "max_quiet": max_quiet, "checked": now.date(), "why": " ".join(why.split()), "url": url}
    if entry["id"] in {s["id"] for s in existing}:
        return say("stop", f"The id {entry['id']} is taken, choose another with --id")
    if wrong := list(_check_entry(entry)):
        return say("stop", "; ".join(wrong))
    return entry, out


def _find_items(client, url, only, opts):
    """The address may be a feed, a page that points to one, or with `only` a page to watch. Returns (kind, url, items)."""
    r = fetch(client, url, **opts)
    try:
        return "rss", url, parse.items_of({"kind": "rss", "only": only}, r.body)
    except ValueError:
        pass
    if only:
        return "page", url, parse.parse_page(r.body, url, only)
    problem = "it isn't a feed, and the page doesn't link to one"
    for found in _feed_links(r.body, r.url or url)[:4]:
        if bad := address_problem(found):
            problem = f"the page names a feed, but {bad}"
            continue
        try:
            return "rss", found, parse.parse_feed(fetch(client, found, **opts).body)
        except (FetchError, ValueError) as err:
            problem = f"the page names a feed, but {found} doesn't work ({err})"
    if path := _likely_path(r.body, url):
        problem += f". To watch the page itself, run again with --only {path}"
    raise ValueError(problem)


def _feed_links(body, base):
    """Feeds announced in the page's head, then ordinary links to one, which are often in the footer."""
    soup = BeautifulSoup(body.decode("utf-8", "replace"), "lxml")
    head = [t for t in soup.find_all("link", href=True) if str(t.get("type", "")).lower() in ("application/rss+xml", "application/atom+xml")]
    head.sort(key=lambda t: "comment" in f"{t.get('title', '')} {t['href']}".lower())
    site = (urlsplit(base).hostname or "").removeprefix("www.")
    plain = [t for t in soup.find_all("a", href=True)
             if re.search(r"(^|/)(rss|feed|atom)(\.xml|\.rss)?/?$|\.rss$", t["href"].split("?")[0], re.I)
             or re.fullmatch(r"(rss|atom)( feed)?", t.get_text(" ", strip=True), re.I)]
    out = [urljoin(base, t["href"].strip()) for t in head]
    out += [u for t in plain if (urlsplit(u := urljoin(base, t["href"].strip())).hostname or "").removeprefix("www.") == site]
    return list(dict.fromkeys(out))


def _likely_path(body, url):
    """The folder most links on a page lead to, as a hint for --only."""
    try:
        items = parse.parse_page(body, url, "/")
    except ValueError:
        return None
    folders = Counter(urlsplit(i["url"]).path.rsplit("/", 1)[0] + "/" for i in items)
    path, count = next(((p, n) for p, n in folders.most_common() if p != "/"), (None, 0))
    return path if count >= MIN_ITEMS else None


def _robots_allow(client, urls, opts):
    try:
        text = fetch(client, urljoin(urls[0], "/robots.txt"), **opts).body.decode("utf-8", "replace")
    except FetchError:
        return True             # no such file means no restrictions
    rules = RobotFileParser()
    rules.parse(text.splitlines())
    return all(rules.can_fetch("beket", u) for u in urls)


def _read_article(client, url, host, opts):
    try:
        body = fetch(client, url.replace("http://", "https://", 1), hosts=[host], **opts).body
    except FetchError:
        return ""
    return parse.html_to_text(body.decode("utf-8", "replace"), page=True)


def _make_id(host, taken):
    names = [n for n in host.split(".")[:-1] if n not in ("www", "blog", "blogs", "feeds", "feed", "co", "com")] or [host.split(".")[0]]
    base = re.sub(r"[^a-z0-9]+", "_", names[-1]).strip("_")[:26]
    base = base if re.match(r"[a-z]", base) else f"s_{base}"
    base = base if len(base) > 1 else f"{base}_feed"
    return next(i for i in [base] + [f"{base}_{n}" for n in range(2, 99)] if i not in taken)


def append(entry, folder=CONTENT):
    """Add an entry at the end of my_sources.yaml, leaving everything above it as it was."""
    path = folder / "my_sources.yaml"
    old = path.read_text("utf-8") if path.is_file() else ""
    text = old.rstrip("\n") + "\n\n" if old.strip() else ""
    new = text + yaml.safe_dump([entry], sort_keys=False, allow_unicode=True, width=1000)
    if problems := validate(_read(folder / "sources.yaml"), yaml.safe_load(new)):
        raise SystemExit("Not added:\n" + "\n".join(f"  {p}" for p in problems))
    path.write_text(new, "utf-8")
