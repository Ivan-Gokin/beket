"""The weekly brief: what the week's reports say about each intelligence requirement. Fixed rules, no scoring, no AI.

build() makes the brief in one language and holds only public reporting. to_check() lists what is left for you to decide,
and where you came across a report; it is never part of the brief.
"""
import csv
import io
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit

import httpx

from . import language
from .content import PLACE
from .extract import defang
from .fetch import FetchError, host_allowed
from .girs import ATTACKS, ELSEWHERE, ENTRY, EXPLOIT, FLAWS, MASS, PEOPLE, SUPPLY
from .landscape import _cell
from .parse import CHECK_FIRST, item_id
from .pipeline import RECENT, read_tables, run_time
from .sources import TOPIC

WEEK, SHORT_WEEK = timedelta(days=7), timedelta(days=5)
LEAD = timedelta(minutes=30)       # a run this long before the time of the brief already writes it, because GitHub often starts late
LINKS, COLUMNS = "brief/links.csv", ("brief", "requirement", "published", "source", "title", "url", "sectors")
KEV_LIMIT, ANSWER_LIMIT, REPORT_LIMIT = 25, 5, 15
REVIEW_LIMIT = SOCIAL_LIMIT = 15
OUTSIDE_LIMIT = 3
WITH_TITLES = ("kev", "epss", "people", "supply", "mass", "shared")       # these answers already show the report, so it isn't listed again
SECTIONS = ("kev", "manual", "alerts", "research")          # originals only: a news site is never cited


def due(state, now, cadence):
    """One brief a week, on the day and time in my_settings.yaml. A run that failed or was skipped is made up for by the next one."""
    day, time, zone = cadence
    here = (now + LEAD).astimezone(zone)
    slot = datetime.combine(here.date() - timedelta(days=(here.weekday() - day) % 7), time, zone)
    if slot > here:
        slot = datetime.combine(slot.date() - WEEK, time, zone)
    return state.get("last_brief", "") < f"{slot.astimezone(timezone.utc) - LEAD:%Y%m%dT%H%M%SZ}"


def period(state, run_id, on_demand=False):
    """The state as this brief should see it. The weekly one covers the time since the last weekly one. One on demand covers the last 7 days,
    and so does a weekly one that would cover less than 5."""
    now, last = run_time(run_id), state.get("last_brief", "")
    if last and (on_demand or now - run_time(last) < SHORT_WEEK):
        return {**state, "last_brief": f"{now - WEEK:%Y%m%dT%H%M%SZ}", "seven_days": True}
    return state


def week(store, state, run_id, needs=None):
    """Everything collected in the period."""
    now, last = run_time(run_id), state.get("last_brief", "")
    oldest = now - (RECENT if last and not state.get("seven_days") else WEEK)
    items = {i["item_id"]: i for i in read_tables(store, "items", last)
             if i["section"] == "manual" or i["published_at"] is None or i["published_at"] >= oldest}
    return now, last, judge(items, needs)


def judge(items, needs):
    """Which products count is a setting, and it may have changed since a flaw was stored."""
    for i in items.values() if needs else ():
        if i["section"] == "kev":
            i["gir"] = needs.assign(i["title"], "", "kev", False)
        elif i.get("gir") == FLAWS and not needs.counts(i["title"]):
            i["gir"] = ""
    return items


def build(store, state, run_id, needs, lang="en", attackers=None, attacks=(), described=()):
    """Return {"title", "sections": [(heading, intro, [(question, [(text, url or None)])])]}."""
    _ = language.load(lang, needs.folder)
    now, last, items = week(store, state, run_id, needs)
    since = run_time(last) if last else now - WEEK
    rows = [i for i in items.values() if i["section"] in SECTIONS]
    rows.sort(key=lambda i: (bool(i.get("topics")), bool(i["kev_cves"]), i["ioc_count"], i["published_at"] or now), reverse=True)
    by_need = {g["id"]: [i for i in rows if i.get("gir") == g["id"]] for g in needs.girs}
    # A report counts for the week it came out in; one that was read late counts too, but an old archive doesn't.
    fresh = lambda r: r["date"] >= since.date().isoformat() or r["run"] > last != "" and r["date"] >= (since - WEEK).date().isoformat()
    attacks_now, cert_now = [r for r in attacks if fresh(r)], [r for r in described if fresh(r)]
    line = lambda i: (_item_line(i, _), i["url"])

    def groups():
        table = {g["group"]: g for g in attackers.table(attacks, now)} if attackers else {}
        out = {}
        for r in attacks_now:
            for g in r["groups"]:
                about = table.get(g, {})
                out[g] = (g + (f", {_(about['service'])}" + (f" ({_(about.get('words') or about['sure'])})" if about.get("sure") else "") if about.get("service") else ""), r["url"])
        return [out[g] for g in sorted(out)]

    def entry():
        year = [r for r in described if r["date"] >= (now - timedelta(days=365)).date().isoformat()]
        for reports, words in ((cert_now, "{names}. From {n} new {team} reports"), (year, "No new {team} report names a way in. Over 12 months: {names}, of {n} reports")):
            count = Counter(t for r in reports for t in r["techniques"].items() if t[0] in ENTRY)
            if count:
                names = ", ".join(f"{name} ({number}): {c}" for (number, name), c in count.most_common(5))
                return [(_(words).format(names=names, n=len(reports), team=PLACE.team), None)]
        return []

    def people():
        seen = {r["url"]: (f"{', '.join(r['groups']) or PLACE.team}: {r['title']}", r["url"]) for r in cert_now if r["people"]}
        seen.update({i["url"]: line(i) for i in by_need.get(ATTACKS, []) if PEOPLE.search(f"{i['title']} {i['summary']}")})
        return list(seen.values())

    def tools():
        out = []
        for n in attackers.news(attacks, last) if attackers and last else []:       # the first brief has nothing to compare with
            text = _("New group: {group}") if n["new"] else _("{group}: new tools {tools}") if n["group"] else _("Not attributed: {tools}")
            using = _(", using {tools}") if n["new"] and n["tools"] else ""
            out.append(((text + using).format(group=n["group"], tools=", ".join(n["tools"][:6])), n["url"]))
        return out

    def cves():
        found = {}
        for i in by_need.get(ATTACKS, []):
            for c in i["cves"]:
                found.setdefault(c, i["url"])
        for r in cert_now:
            for c in r["cves"]:
                found.setdefault(c, r["url"])
        return sorted(found.items(), reverse=True)

    flaws, elsewhere = by_need.get(FLAWS, []), by_need.get(ELSEWHERE, [])
    unwatched = [i for i in rows if not i.get("gir") and needs.flaw(i["title"], i["section"]) and i["section"] != "manual" and not i.get("topics")]
    order = [name for name, _pattern in needs.watched]
    kind = lambda i: needs.product(i["title"])

    def kev():
        """By type of product, the most urgent first. Exploited flaws in other products get one line, so nothing is hidden."""
        ours = sorted((i for i in flaws if i["section"] == "kev"), key=lambda i: (order.index(kind(i)) if kind(i) else -1, i["kev_due"] or ""))
        lines = [((f"{_(kind(i))}: " if kind(i) else "") + line(i)[0], i["url"]) for i in ours]
        names = Counter(i["title"] for i in unwatched if i["section"] == "kev")
        return _cut(lines, KEV_LIMIT, _) + ([(_("Also exploited, but outside the products we watch: {names}").format(names="; ".join(names)), None)] if names else [])

    about = lambda i: f"{i['title']} {i['summary']}"
    answers = {
        "groups": groups, "entry": entry, "people": people, "fresh": tools, "cves": cves,
        "kev": kev,
        "epss": lambda: [(line(i)[0] + (" · " + _("mentions a public exploit") if EXPLOIT.search(about(i)) else ""), i["url"])
                         for i in flaws if i["section"] != "kev" and ((i["epss_max"] or 0) >= 0.5 or EXPLOIT.search(about(i)))],
        "supply": lambda: [line(i) for i in elsewhere if SUPPLY.search(about(i))],
        "shared": lambda: [line(i) for i in elsewhere if needs.through_shared(i["title"]) and not SUPPLY.search(about(i))],
        "mass": lambda: [line(i) for i in elsewhere if MASS.search(about(i)) and not SUPPLY.search(about(i)) and not needs.through_shared(i["title"])]}

    sections, cannot = [], []
    for g in needs.girs:
        parts, shown = [], set()
        for p in g["parts"]:
            question = f"{p['id']}. {_(p['question'])}"
            verdict, colon, why = p["answer"].partition(": ")
            if verdict == "no":
                cannot.append((f"{question} {_(why)}", None))
            elif verdict == "partly":
                parts.append((question, [(_(why), None)]))
            else:
                lines = answers[p["answer"]]()
                if p["answer"] in WITH_TITLES:
                    shown.update(url for _text, url in lines)
                parts.append((question, (lines if p["answer"] == "kev" else _cut(lines, ANSWER_LIMIT, _)) or [(_("Nothing in this week's reports."), None)]))
        if rest := [line(i) for i in by_need[g["id"]] if i["url"] not in shown]:
            parts.append((_("Other reports"), _cut(rest, REPORT_LIMIT, _)))
        if g["id"] == FLAWS and (others := sum(i["section"] != "kev" for i in unwatched)):
            parts.append(("", [(_("Other reports on flaws in products we don't watch: {n}").format(n=others), None)]))
        sections.append((f"{g['id']}: {_(g['name'])}", _(g["question"]) + (f" {_('Helps you decide')}: {_(g['decision'])}" if g.get("decision") else ""), parts))
    outside = [i for i in rows if not i.get("gir") and i not in unwatched]
    kept = [line(i) for i in outside if i["section"] == "manual" or i.get("topics") or i["kev_cves"]]
    if outside:
        rest = [(_("Other reports that served no requirement: {n}").format(n=len(outside) - len(kept)), None)] if len(outside) > len(kept) else []
        sections.append((_("Outside the requirements"), "", [("", _cut(kept, REPORT_LIMIT, _) + rest)]))
    if cannot:
        sections.append((_("What this brief can't answer"), "", [("", cannot)]))
    form = "%d.%m.%Y" if lang == "uk" else "%d %B %Y"
    return {"open": _("open"), "title": _("Weekly brief, {start} to {end}").format(start=f"{since:{form}}", end=f"{now:{form}}"), "sections": sections}


def remember(store, state, run_id, content, attacks=()):
    """Add each report the brief links to, once a day, to a list that is never deleted. It outlives the brief and the tables. The day matters: the site shows only what an approved brief linked to."""
    _now, _last, items = week(store, state, run_id)
    shown = {url for _h, _i, parts in content["sections"] for _q, lines in parts for _t, url in lines if url}
    old = list(csv.DictReader(io.StringIO((store.get(LINKS) or b"").decode())))
    known = {r["url"] for r in old if r["brief"] == f"{_now:%Y-%m-%d}"}
    new = {r["url"]: (ATTACKS, r["date"], r["source"], r["title"], r["url"], " ".join(r.get("sectors") or [])) for r in attacks}
    new.update({i["url"]: (i.get("gir") or "", f"{i['published_at']:%Y-%m-%d}" if i["published_at"] else "", i["source_id"], i["title"], i["url"], " ".join(i.get("sectors") or [])) for i in items.values()})
    out = io.StringIO()
    write = csv.writer(out, lineterminator="\n")
    write.writerow(COLUMNS)
    write.writerows([r.get(c) or "" for c in COLUMNS] for r in old)
    write.writerows([f"{_now:%Y-%m-%d}", *map(_cell, new[url])] for url in sorted(shown & set(new) - known, key=lambda u: new[u]))
    store.put(LINKS, out.getvalue().encode())


def _cut(lines, limit, _):
    return lines[:limit] + ([(_("and {n} more in the items table").format(n=len(lines) - limit), None)] if len(lines) > limit else [])


def to_check(store, state, sources, run_id, needs, attackers=None, attacks=(), links=None):
    """[(heading, [(text, url or None)])]: decisions and trouble, for you alone."""
    now, last, items = week(store, state, run_id, needs)
    sharers, pointed = _shared(items, state)
    out = []
    same = lambda phrase: phrase
    found = [(i, [urlsplit(u).hostname for u in i.get("via") or []], sorted(sharers.get(i["item_id"], ()))) for i in items.values()]
    lines = [(" · ".join([i["title"]] + (["found at " + _few(via)] if via else []) + (["shared by " + _few(who)] if who else [])), i["url"]) for i, via, who in found if via or who]
    out.append(("Where you came across them", _cut(lines, SOCIAL_LIMIT, same)))
    out.append(("From people you follow, not collected yet", _social_lines(items, pointed, sources, now)))

    known = [h for s in sources if s.get("section") in ("alerts", "research") for h in s["hosts"]]
    alone = [i for i in items.values() if i["section"] == "news" and (i.get("gir") or i.get("topics")) and not any(item_id(u) in items for u in i.get("links") or [])]
    lines = [(i["title"], next((u for u in i.get("links") or [] if host_allowed(u, known)), i["url"])) for i in alone]
    out.append(("Only in the news: look for the original", _cut(lines, SOCIAL_LIMIT, same)))

    review = {}
    for i in read_tables(store, "iocs", last):
        if i["status"] == "review" and i["item_id"] in items:
            review.setdefault((i["type"], i["value"]), i)
    lines = [(f"{defang(i['value'])}: {_reason(i['flags'])}. From {items[i['item_id']]['title'][:80]}", None) for i in list(review.values())[:REVIEW_LIMIT]]
    if len(review) > REVIEW_LIMIT:
        lines.append((f"and {len(review) - REVIEW_LIMIT} more in the iocs table", None))
    out.append(("IOCs to check by hand", lines))

    out.append(("Group names to check", [(f"{number} may be another name for {a['group']}. If you agree, add to content/my_groups.yaml: "
                                          f"- {{name: {a['group']}, also: [{number}]}}", a["url"])
                                         for number, a in sorted(state.get("aliases", {}).items()) if a["run"] > last]))
    if last and attackers:
        out.append(("New groups to judge", [(f"{n['group']}: picks its victims or attacks anyone? Add it to content/my_landscape.yaml", n["url"])
                                            for n in attackers.news(attacks, last) if n["new"] and not n["judged"]]))
    if last and links:
        out.append(("Possible links between groups", links.news(attacks, last)[:REVIEW_LIMIT]))
    if last and attackers and links:
        out.append(("Tools that point to another cluster", [(f"{a or 'No group named'} and {b}: {', '.join(tools)}", r["url"])
                                                             for a, b, tools, r in attackers.clusters.hints(attacks, links.known) if r["run"] > last][:REVIEW_LIMIT]))
    month = [i for i in read_tables(store, "items", f"{now - timedelta(days=30):%Y%m%dT%H%M%SZ}") if i.get("gir") is not None]
    if month and last:
        out.append(("Requirements without reports", [(f"{g['id']}: nothing for 30 days. Is it quiet, or is a source missing?", None)
                                                     for g in needs.girs if not any(i["gir"] == g["id"] for i in month)]))
    missed = [i for i in month if not i["gir"] and (i["section"] == "manual" or i.get("topics") or not needs.flaw(i["title"], i["section"])) and (i["section"] == "manual" or i.get("topics") or i["kev_cves"])]
    if len(missed) >= OUTSIDE_LIMIT:
        out.append(("Is a requirement missing?", [(f"{len(missed)} important reports in 30 days fit none of your requirements. If they have something in common, change content/my_girs.yaml", None)]
                    + [(i["title"], i["url"]) for i in missed[-OUTSIDE_LIMIT:]]))
    out.append(("Feeds needing attention", [(t, None) for t in feed_trouble(state, sources, now)]))
    return [(heading, lines) for heading, lines in out if lines]


def _reason(flags):
    flag = flags[0].removeprefix("List of ").removeprefix("known ")
    return f"on {len(flags)} lists, including \"{flag}\"" if len(flags) > 1 else f"\"{flag}\""


def _shared(items, state):
    """Match posts to the reports they link to. Returns ({item: accounts}, {link to a report we don't have: posts})."""
    sharers, pointed = {}, {}
    for post in items.values():
        for url in (post.get("links") or []) if post["section"] == "social" else []:
            target = item_id(url)
            if target in items:
                sharers.setdefault(target, set()).add(post["source_id"])
            elif target not in state["seen"]:
                pointed.setdefault(url, []).append(post)
    return sharers, pointed


def _social_lines(items, pointed, sources, now):
    known = [h for s in sources if s.get("section") in ("alerts", "research") for h in s["hosts"]]
    rows = []
    for url, posts in pointed.items():
        who = sorted({p["source_id"] for p in posts})
        if len(who) == 1 and not host_allowed(url, known) and not any(TOPIC.search(p["summary"]) for p in posts):
            continue        # general news and private interests
        rows.append(((any(p.get("topics") for p in posts), len(who), host_allowed(url, known), max(p["published_at"] or now for p in posts)),
                     f"{posts[0]['title'][:100]} ({urlsplit(url).hostname}, shared by {_few(who)})", url))
    for p in items.values():        # a post with its own findings and no report behind it
        if p["section"] == "social" and not p.get("links") and (p["cves"] or p["uacs"] or p["ioc_count"]):
            rows.append(((bool(p.get("topics")), 1, False, p["published_at"] or now), _item_line(p, lambda phrase: phrase) + " · no report linked", p["url"]))
    rows.sort(key=lambda r: r[0], reverse=True)
    lines = [(text, url) for _, text, url in rows[:SOCIAL_LIMIT]]
    return lines + ([(f"and {len(rows) - SOCIAL_LIMIT} more in the items table", None)] if len(rows) > SOCIAL_LIMIT else [])


def _item_line(i, _):
    if i["section"] == "kev":
        days = (date.fromisoformat(i["kev_due"]) - i["published_at"].date()).days
        bits = [f"{i['cves'][0]} {i['title']}", _("{n}-day deadline ({date})").format(n=days, date=i["kev_due"])]
        if i["summary"] == CHECK_FIRST:
            bits.append(_("look for a break-in first, says CISA"))
    else:
        bits = [f"{i['title']} ({i['source_id']})"]
        if i.get("groups") or i.get("topics"):
            bits.append(_few(i.get("groups") or [_(t) for t in i["topics"]]))
        if i["kev_cves"]:
            bits.append(_("exploited: {cves}").format(cves=_few(i["kev_cves"])))
        elif i["cves"]:
            bits.append(_few(i["cves"]))
        if i["ioc_count"]:
            bits.append(f"{i['ioc_count']} IOC")
    if i["epss_max"] is not None and i["epss_max"] >= 0.1:
        bits.append(f"EPSS {i['epss_max']:.0%}")
    return " · ".join(bits)


def _few(values, n=3):
    return ", ".join(values[:n]) + (f" +{len(values) - n}" if len(values) > n else "")


def feed_trouble(state, sources, now):
    out = []
    for src in sources:
        h = state["health"].get(src["id"])
        if not h:
            continue
        if h["fails"] >= 2:
            out.append(f"{src['id']}: failed {h['fails']} runs in a row, last error: {h['error']}")
        elif "newest" in h:
            quiet = (now - datetime.fromisoformat(h["newest"])).days
            if quiet > src["max_quiet"]:
                out.append(f"{src['id']}: nothing new for {quiet} days (limit {src['max_quiet']})")
    archive = state.get("cert_ua", {})
    if archive.get("error"):
        out.append(f"{PLACE.team} table: {archive['error']}. It has {archive.get('have', 0)} of {archive.get('total', '?')} reports, and the next run tries again")
    if "cleaned" in state and (now - datetime.fromisoformat(state["cleaned"])).days > 7:
        out.append(f"old data has not been deleted since {state['cleaned'][:10]}")
    return out


def to_text(brief=None, check=()):
    out = [brief["title"]] if brief else []
    for heading, intro, parts in brief["sections"] if brief else ():
        out += ["", heading.upper()] + ([intro] if intro else [])
        for question, lines in parts:
            out += (["", question] if question else []) + _plain(lines)
    for heading, lines in check:
        out += ["", heading.upper()] + _plain(lines)
    return "\n".join(out).strip("\n") + "\n"


def _plain(lines):
    return [f"- {text}" + (f"\n  {url}" if url else "") for text, url in lines]


def to_markdown(brief=None, check=(), title=""):
    out = [f"# {escape(brief['title'] if brief else title)}"]
    for heading, intro, parts in brief["sections"] if brief else ():
        out += ["", f"## {escape(heading)}", ""] + ([escape(intro), ""] if intro else [])
        for question, lines in parts:
            out += ([f"**{escape(question)}**", ""] if question else []) + _bullets(lines, brief.get("open", "open")) + [""]
    for heading, lines in check:
        out += ["", f"## {heading}", ""] + _bullets(lines)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip("\n") + "\n"


def _bullets(lines, word="open"):
    return [f"- {escape(text)}" + (f" [{word}]({_safe_url(url)})" if url else "") for text, url in lines]


def escape(text):
    """Titles come from other people's sites and must not turn into Markdown."""
    return re.sub(r"([\\`*_\[\]<>!|#~])", r"\\\1", " ".join(text.split()))


def _safe_url(url):
    return re.sub(r"[\s()<>\"\\]", lambda m: f"%{ord(m.group()):02X}", url)


def send_telegram(client, token, chat_id, text):
    parts, part = [], ""
    for line in text.splitlines(keepends=True):
        line = line[:3500]
        if len(part) + len(line) > 3800:
            parts.append(part)
            part = ""
        part += line
    for chunk in parts + [part]:
        try:
            r = client.post(f"https://api.telegram.org/bot{token}/sendMessage",
                            json={"chat_id": chat_id, "text": chunk, "link_preview_options": {"is_disabled": True}})
        except httpx.HTTPError as err:       # the URL holds the token, so never re-raise as is
            raise FetchError(f"Telegram: {type(err).__name__}") from None
        if r.status_code != 200:
            raise FetchError(f"Telegram refused the message: HTTP {r.status_code}")
