"""The public site: plain pages in two languages, built from what a person has approved. No AI, nothing to run on a server.

What gets in: groups, links, clusters and threats with a "reviewed" date, the pages named in my_site.yaml, and briefs approved with
"python -m cti approve". The check list, IOCs and report texts never do."""
import csv
import html
import io
import json
import re
import shutil
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote, urlsplit

import yaml

from . import bulletin, girs, guide, knowledge, landscape, language, method, relations, team, ttps
from .content import CONTENT, ENGINE, PLACE, read
from .guide import _, _cap, _host, _many, _url

STATIC = ENGINE / "site"
BRIEFS = "site/briefs.json"
RUN = re.compile(r"brief/(\d{8}T\d{6}Z)\.en\.md")
RUN_ID = re.compile(r"\d{8}T\d{6}Z")
MOVED = {"uk": "", "en": "en/"}        # where each language lives on the site
PAGES = ("reports", "older", "names", "tools", "watch", "plan", *method.PAGES)
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
AIMS = ("targeted", "mass", "both")
EARLIER = 3             # issues before the newest one, shown with their headlines on the front page
SUN = '<circle cx="12" cy="12" r="4.2" fill="currentColor"/><path stroke="currentColor" stroke-width="2" stroke-linecap="round" d="M12 2.5v2.6M12 18.9v2.6M2.5 12h2.6M18.9 12h2.6M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/>'
MOON = '<path fill="currentColor" d="M20.2 14.6A8.6 8.6 0 0 1 9.4 3.8a8.6 8.6 0 1 0 10.8 10.8z"/>'
ICON = '''<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 8 8'%3E%3Cpath fill='%23ff4a1c' d='M0 0h8v8H0z'/%3E%3Cpath d='M3 1h2v6H3z'/%3E%3C/svg%3E">'''
MARKS = re.compile(r"\{\w+\}")


def settings(folder=CONTENT):
    """{"name": {"en", "uk"}, "pages": {page: the day it was approved}}"""
    path = folder / "my_site.yaml"
    try:
        mine = (yaml.safe_load(path.read_text("utf-8")) if path.is_file() else None) or {}
    except yaml.YAMLError as err:
        raise SystemExit(f"my_site.yaml is not valid YAML: {err}") from None
    pages, name = (mine.get("pages") or {}, mine.get("name") or {}) if isinstance(mine, dict) else (None, None)
    if not isinstance(mine, dict) or set(mine) - {"name", "pages"} or not isinstance(pages, dict) or set(pages) - set(PAGES) or not all(isinstance(d, date) for d in pages.values()) \
            or not isinstance(name, dict) or set(name) - {"en", "uk"} or not all(isinstance(n, str) for n in name.values()):
        raise SystemExit(f"my_site.yaml takes name, with en and uk, and pages: {', '.join(PAGES)}, each with the day you approved it")
    return {"name": {**load_texts(folder)["texts"]["name"], **name}, "pages": pages}


def load_texts(folder=CONTENT):
    """Every text of the site from site.yaml. Each one must exist in every language and keep the same {marks}."""
    data = read("site.yaml", folder)
    for key, text in (data.get("texts") or {}).items():
        if not isinstance(text, dict) or set(text) != set(language.LANGUAGES) or not all(isinstance(t, str) and t.strip() for t in text.values()):
            raise SystemExit(f"site.yaml: {key} needs a text for each of {', '.join(language.LANGUAGES)}")
        if len({tuple(sorted(MARKS.findall(t))) for t in text.values()}) > 1:
            raise SystemExit(f"site.yaml: {key} has different marks in braces in its languages")
    for key, forms in (data.get("counted") or {}).items():
        if not isinstance(forms, dict) or [len(forms.get(lang) or ()) for lang in language.LANGUAGES] != [2, 3]:
            raise SystemExit(f"site.yaml: counted, {key}: en needs 2 forms and uk 3")
    if not {"texts", "counted"} <= set(data):
        raise SystemExit("site.yaml needs texts and counted")
    return data


# ---------- approved briefs ----------

def approved(store):
    return json.loads(store.get(BRIEFS) or b"{}")


def approve(store, run_id="", take_down=False):
    """Approve a stored brief, the newest unless you name one. Returns its run."""
    known, stored = approved(store), sorted(m[1] for key in store.list("brief/") if (m := RUN.fullmatch(key)))
    choice = sorted(known) if take_down else stored
    run_id = run_id or (choice[-1] if choice else "")
    if run_id not in choice:
        raise SystemExit(f"There is no {'approved ' if take_down else ''}brief {run_id}".rstrip() + f". Known: {', '.join(choice[-5:]) or 'none'}")
    if take_down:
        del known[run_id]
    else:
        known[run_id] = datetime.now().date().isoformat()
    store.put(BRIEFS, json.dumps(known, sort_keys=True).encode())
    return run_id


def read_brief(text):
    """Our own Markdown back into (title, [(heading, intro, [(question, [(text, address or None)])])])."""
    plain = lambda t: re.sub(r"\\(.)", r"\1", t)
    title, sections = "", []
    for line in text.splitlines():
        if line.startswith("# "):
            title = plain(line[2:])
        elif line.startswith("## "):
            sections.append((plain(line[3:]), [], []))
        elif not line.strip() or not sections:
            continue
        elif m := re.fullmatch(r"\*\*(.+)\*\*", line):
            sections[-1][2].append((plain(m[1]), []))
        elif line.startswith("- "):
            if not sections[-1][2]:
                sections[-1][2].append(("", []))
            m = re.fullmatch(r"- (.*) \[[^\[\]\\]+\]\((https?://[^()\s]+)\)", line)
            sections[-1][2][-1][1].append((plain(m[1]), m[2]) if m else (plain(line[2:]), None))
        else:
            sections[-1][1].append(plain(line))
    return title, [(h, " ".join(i), parts) for h, i, parts in sections]


# ---------- building ----------

class Site(guide.Guide, method.Method):
    def __init__(self, store, rules, now, preview=False, folder=CONTENT, address=""):
        self.store, self.now, self.preview, self.address = store, now, preview, address.rstrip("/")
        self.set, self.words, self.texts, self.look = settings(folder), language.load("uk", folder), load_texts(folder), folder / "look"
        self.land, links, techniques = landscape.Landscape(rules, folder), relations.Links(rules, folder), team.Techniques()
        self.base, self.needs = knowledge.Base(store, techniques, folder), girs.Requirements(folder)
        raw = team.saved(store)
        self.rows = self.land.rows(store, team.for_landscape(raw, self.land, links, techniques))
        ok = lambda x: preview or x.get("reviewed")
        self.table = [g for g in self.land.table(self.rows, now) if ok(g)]
        names = {g["group"] for g in self.table}
        self.links = [r for r in links.shown if ok(r)]
        self.kin = {}                                       # group: [(words before the other group, the other group, link)]
        for r in sorted(self.links, key=lambda r: relations.KINDS.index(r["link"])):
            a, b = links.group(r["from"]), links.group(r["to"])
            if a != b and r["link"] not in relations.SAME:
                self.kin.setdefault(a, []).append((f'link {r["link"]}', r["to"], r))
                self.kin.setdefault(b, []).append((f'back {r["link"]}', r["from"], r))
        self.same = {r["from"]: r for r in self.links if r["link"] in relations.SAME}       # a number that belongs to a group
        self.elsewhere = [e for e in self.land.not_here_yet(self.rows) if ok(e)]
        self.older = self.land.older(self.rows, now) if self.page_ok("older") else [c for c in self.land.older(self.rows, now) if c["reviewed"]]
        self.reports = [team.describe(r, self.land, techniques) for r in reversed(raw)] if self.page_ok("reports") else []
        self.mine = [r for r in self.rows if names & set(r["groups"])]
        runs = approved(store)
        if preview:
            runs = {**{m[1]: "" for key in store.list("brief/") if (m := RUN.fullmatch(key))}, **runs}
        self.briefs = {}        # day: {language: brief}; the last one approved for a day wins
        for run in sorted(runs):
            pair = {lang: store.get(f"brief/{run}.{lang}.md") for lang in language.LANGUAGES}
            if all(pair.values()):
                self.briefs[f"{run[:4]}-{run[4:6]}-{run[6:8]}"] = {lang: read_brief(body.decode()) for lang, body in pair.items()}
        self.bulletins = {day: bulletin.load(day, folder) for day in bulletin.days(folder)}        # a file there is already approved
        self.issues = sorted({*self.briefs, *self.bulletins})
        self.covered = self._covered({f"{r[:4]}-{r[4:6]}-{r[6:8]}" for r in runs}, raw)
        self.tool_from = {(g, t): (r["date"], r["url"]) for r in self.rows for t in r["tools"] for g in r["groups"]}
        self.also = {}
        for key, groups in rules.names.items():
            for g in groups:
                self.also.setdefault(g, set()).add(key)
        self.prepare(rules, folder)
        self.prepare_method(folder)

    def page_ok(self, name):
        return self.preview or name in self.set["pages"]

    def _covered(self, days, raw):
        """Every report that an approved brief linked to or that stands behind an approved group, newest first. This list never shrinks by itself."""
        hits, titles = {g["group"]: g["hits"] for g in self.table}, {r["url"]: r["title"] for r in raw}
        self.about = {}         # url: the groups of a report without a title
        out, self.speaks = {r["url"]: (r["date"], self.source(r), r["title"] or titles.get(r["url"], ""), r["url"], girs.ATTACKS) for r in self.mine}, {}
        for r in self.mine:         # url: (types of organisation it speaks of, types its groups go after)
            own, via = self.speaks.setdefault(r["url"], (set(), set()))
            self.about[r["url"]] = sorted({*self.about.get(r["url"], ()), *(g for g in r["groups"] if g in hits)})
            own.update(r.get("victims") or (), *(r.get("victims_by") or {}).values())         # a field only mentioned in a report is no victim
            via.update(h for g in r["groups"] for h in hits.get(g, ()))
        ours = set(self.speaks)             # for these only the victims count, as said above
        dates = {}
        for r in csv.DictReader(io.StringIO((self.store.get("brief/links.csv") or b"").decode())):
            dates[r["url"]] = r["published"]
            if r["brief"] in days:
                out.setdefault(r["url"], (r["published"], _host(r["url"]), r["title"], r["url"], r["requirement"]))
                if r["url"] not in ours:
                    self.speaks.setdefault(r["url"], (set(), set()))[0].update((r.get("sectors") or "").split() or knowledge.sectors_in(r["title"], ""))
        for day, pair in self.bulletins.items():        # a report cited in a bulletin; its date is known if the pipeline has seen it
            for (need, _title, url, source, _mark) in bulletin.news(pair["en"]):
                out.setdefault(url, (dates.get(url, day), source, _title, url, need))
        return sorted(out.values(), key=lambda r: (r[0], r[2]), reverse=True)

    @staticmethod
    def source(row):
        return _host(row["url"]) if row["run"] else row["source"]        # the pipeline knows a source by its short id only

    def empty(self):
        return not (self.table or self.issues)

    # ---------- wording ----------

    def t(self, key, **values):
        text = self.texts["texts"].get(key)
        if text is None:
            raise SystemExit(f"site.yaml has no text called {key}")
        return text[self.lang].format(**values) if values else text[self.lang]

    def counted(self, n, word):
        forms = self.texts["counted"][word][self.lang]
        return forms[n != 1] if self.lang == "en" else _many(n, *forms)

    def example(self, page):
        return _((self.texts.get("examples") or {}).get(page, ""))

    def say(self, phrase):
        return phrase if self.lang == "en" else self.words(phrase)

    def by(self, source):
        """A source's name. The small words in it are translated too."""
        if self.lang == "en" or self.words(source) != source:
            return self.say(source)
        for old, new in self.texts.get("source_names") or []:
            source = source.replace(old, new)
        return source

    def day(self, iso):
        p = [int(x) for x in iso.split("-")] if iso else []
        if self.lang == "uk":
            return ".".join(f"{x:02d}" for x in reversed(p))
        return " ".join([str(x) for x in p[2:]] + [MONTHS[m - 1] for m in p[1:2]] + [str(y) for y in p[:1]])

    def name(self, group):
        if group.endswith(" campaign"):
            return self.t("campaign", name=group[:-9])
        return (self.texts.get("short_names") or {}).get(group, group)

    # ---------- shared parts ----------

    def link(self, page):
        page, at, anchor = page.partition("#")
        return f"{page}.html{at}{anchor}"

    def switch(self):
        """A sun and a moon, if the look has a dark theme. theme.js shows them, so without scripts there is no dead button."""
        css = self.look / "look.css"
        if not css.is_file() or '[data-theme="dark"]' not in css.read_text("utf-8"):
            return ""
        button = lambda key, icon: f'<button type="button" data-set="{key}" aria-label="{self.t("theme-" + key)}" title="{self.t("theme-" + key)}"><svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">{icon}</svg></button>'
        return f'<div class="theme" id="theme" role="group" aria-label="{self.t("theme")}" hidden>{button("light", SUN)}{button("dark", MOON)}</div>'

    def shell(self, page, title, body, hot=False):
        other = "uk" if self.lang == "en" else "en"
        up = "../" if self.lang == "en" else ""
        there = lambda lang: ("../" if self.lang == "en" else "en/") + self.link(page) if lang == other else self.link(page)
        shelves = [[(p, self.t("base-" + p)) for p in pages] for pages in (self.shelf(), self.method_shelf())]
        shelf = next((s for s in shelves if page in dict(s)), [])       # the pages that stand next to this one
        base, how = (s[0][0] if s else "" for s in shelves)
        menu = [("index", self.t('weekly-brief'), self.issues), ("start", self.t("menu-start"), self.table), ("campaigns", self.t("campaigns-title"), self.campaigns), ("groups", self.t('threat-landscape'), self.table), (base, self.t("menu-base"), base),
                (how, self.t("menu-method"), how), ("index#about", self.t("about"), True)]
        on = lambda p: ' aria-current="page"' if p == page or p == "index" and page.startswith("brief-") or p in (base, how) and p in dict(shelf) else ""
        tabs = "".join(f'<a href="{self.link(p)}"{" aria-current=page" if p == page else ""}>{t}</a>' for p, t in shelf) if len(shelf) > 1 else ""
        nav = "".join(f'<a href="{self.link(p)}"{on(p)}>{t}</a>\n' for p, t, there_is in menu if there_is)
        lang = "".join(f'<span lang="{k}" aria-current="true">{t}</span>' if k == self.lang else f'<a href="{there(k)}" lang="{k}" hreflang="{k}">{t}</a>' for k, t in reversed(self.texts["texts"]["language"].items()))
        alternate = "".join(f'<link rel="alternate" hreflang="{k}" href="{self.address}/{"en/" if k == "en" else ""}{self.link(page)}">\n' for k in language.LANGUAGES) if self.address else ""
        site = _(self.set["name"][self.lang])
        banner = f'<div class="preview"><div class="w">{self.t('preview-banner')}</div></div>\n' if self.preview else ""
        newest = max((r["date"] for r in self.mine), default="")
        header = f'''<div class="bar"><header><div class="w"><a class="brand" href="{self.link('index')}">{site}</a>
<nav aria-label="{self.t('main-menu')}">{nav}</nav><div class="side"><span class="lang">{lang}</span>{self.switch()}</div></div></header></div>'''
        archive = f' <a href="{self.link("archive")}">{self.t("archive")}</a>' if self.covered else ""
        tlp = f' <a href="{self.link("scales")}#tlp">{_(self.method["scales"]["tlp"]["ours"])}</a>' if "scales" in self.method_shelf() else ""
        look = f'\n<link rel="stylesheet" href="{up}look/look.css">' if (self.look / "look.css").is_file() else ""
        icon = f'<link rel="icon" href="{up}look/icon.svg">' if (self.look / "icon.svg").is_file() else ICON
        return f'''<!doctype html>
<html lang="{self.lang}" class="nojs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self'; font-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>{_(title)}{" · " + site if page != "index" else ""}</title>
<meta name="description" content="{self.t('description')}">
{icon}
{alternate}<script src="{up}theme.js"></script>
<link rel="stylesheet" href="{up}style.css">{look}
<link rel="alternate" type="application/rss+xml" title="{site}" href="feed.xml">
</head>
<body>
<a class="skip" href="#main">{self.t('skip')}</a>
{banner}{'<div class="hot">' + header + "</div>" if hot else header}
<main id="main">{'<div class="hot">' if hot else ""}
{f'<nav class="tabs w" aria-label="{self.t("menu-method" if how in dict(shelf) else "menu-base")}">{tabs}</nav>' if tabs else ""}{body}</main>
<footer><div class="w"><span>{self.t('public-sources-only')}{f" {self.t('newest-report')}: {self.day(newest)}" if newest else ""}</span>
<a href="{self.link('index')}#about">{self.t('about')}</a>{archive}{tlp} {self.report(page)}
{f'<a href="{up}data/groups.csv">{self.t("groups-csv")}</a><a href="{up}data/links.csv">{self.t("links-csv")}</a><a href="{up}data/landscape.json">JSON</a>' if self.table else ""}<a href="feed.xml">RSS</a></div></footer>
<script src="{up}heat.js"></script>
<script src="{up}profile.js"></script>
<script src="{up}app.js"></script>
</body>
</html>
'''

    def top(self, title, text):
        return f'<div class="w top"><h1>{title}</h1><p>{text}</p></div>\n'

    def made(self):
        if self.preview:
            return f'<p class="note">{self.t('made-preview')}</p>\n'
        return f'<p class="note">{self.t('made')}</p>\n'

    def newest(self):
        return "brief-" + max(self.issues, default="")

    # ---------- pages ----------

    def index(self):
        end = self.now.year * 12 + self.now.month
        start = end - 25
        at = lambda y, m, d=1: ((y * 12 + m - start) + (d - 1) / 31) / 26 * 100
        since = f"{(start - 1) // 12}-{(start - 1) % 12 + 1:02d}"
        ticks = [(y, m) for y in range(self.now.year - 2, self.now.year + 1) for m in (1, 7) if 0 <= at(y, m) < 97]
        lanes, bars = "", "".join(f'<span class="tick" style="left:{at(y, m):.1f}%"></span>' for y, m in ticks)
        count = lambda g: sum(g["group"] in r["groups"] and r["date"] >= since for r in self.rows)
        for g in sorted((g for g in self.table if count(g)), key=lambda g: (count(g), g["last"]), reverse=True)[:10]:
            last, marks = [], ""
            for r in reversed([r for r in self.rows if g["group"] in r["groups"] and r["date"] >= since]):
                x = at(*map(int, r["date"].split("-")))
                lane = next((n for n, v in enumerate(last) if v - x >= 7), len(last))
                last[lane:lane + 1] = [x]
                label = _(f"{self.name(g['group'])}, {self.day(r['date'])}: {self.by(self.source(r))}")
                marks += f'<a class="adm" href="{_url(r["url"])}" title="{label}" aria-label="{label}" style="left:{x:.2f}%;top:{lane * 26}px"><span class="{g["aim"]}"></span></a>'
            lanes += f'<div class="lane"><b>{"★ " if g["most_active"] else ""}{_(self.name(g["group"]))}</b><div style="height:{len(last) * 26 + 4}px">{bars}{marks}</div></div>\n'
        n, reports = len(self.table), len({r["url"] for r in self.mine})
        legend = "".join(f'<span><i class="key {k}" aria-hidden="true"></i>{self.t("aim-" + k)}</span>' for k in AIMS)
        axis = "".join(f'<span style="left:{at(y, m):.1f}%">{y if m == 1 else self.t('july')}</span>' for y, m in ticks)
        title = self.t("chart-title", n=n, groups=self.counted(n, "groups"), m=reports, reports=self.counted(reports, "reports"))
        lead = self.lead()
        body = f'''<div class="w top">{"<h2 class=big>" if lead else "<h1>"}{self.t("home-title")}{"</h2>" if lead else "</h1>"}<div><p>{self.t("home-intro")}</p><a class="go" href="{self.link("start")}">{self.t("home-go")}</a></div></div>
<ol class="w path">{"".join(f"<li><b>{self.t(f'step-{k}')}</b></li>" for k in (1, 2, 3, 4))}</ol>''' if self.table else "" if lead else self.top(self.set["name"][self.lang], self.t("description") + (f". <b>{self.t('soon')}</b>" if self.empty() else ""))
        marked = f'<span style="display:block">{self.starred()}</span>' if self.starred() else ""
        body += f'''<section class="w chart"><h2>{title}</h2><p class="text">{self.t('chart-intro')}</p><div class="legend">{legend}{marked}</div>
{lanes}<div class="lane axis"><b></b><div>{axis}</div></div>
<p class="text">{self.t('chart-gap')} <a href="{self.link('groups')}"><b>{self.t('chart-more')}</b></a></p></section></div>
''' if self.table else "" if lead else "</div>\n"
        body = lead + (f'<div class="hot">{body}' if lead and body else body)         # what most readers come for stands first
        body += f'''<section id="about" class="how"><div class="w"><h2>{self.t('about')}</h2><p>{self.t('about-text')}{f' <a href="{self.link("pipeline")}">{self.t("how-pipeline")}</a>' if "pipeline" in self.method_shelf() else ""}</p>
<p><b>{self.t('how-rules-title')}</b> {self.t('how-rules')}</p>
<p><b>{self.t('how-person-title')}</b> {self.t('how-person')}</p>
<p><b>{self.t('how-tracking-title')}</b> {self.t('how-tracking')}</p></div></section>
'''
        return self.shell("index", self.set["name"][self.lang], body, hot=True)

    def mark(self, r):
        """[B2] after a relationship: the letter rates the source, the number the claim. It opens the source."""
        scale = self.t("mark-means", letter=self.t(f'letter-{r["rating"][0].lower()}'), number=self.t(f'number-{r["rating"][1]}'))
        return f'<a class="adm" href="{_url(r["url"])}" title="{_(scale)}. {_(self.by(r["by"]))}, {_(self.day(r["date"]))}">[{r["rating"]}]</a>'

    def relatives(self, group):
        """What links this group to others, each with its mark."""
        lines = [f'{self.t(words)} {_(self.name(other))} {self.mark(r)}' for words, other, r in self.kin.get(group, [])]
        return _cap("; ".join(lines))

    def mark_legend(self, groups):
        shown = any(self.kin.get(g["group"]) or set(g["numbers"]) & set(self.same) for g in groups)
        return f'<p class="s">{self.t("mark-legend")} <a href="{self.link("links")}">{self.t("mark-scale")}</a></p>' if shown else ""

    def starred(self):
        """What the star means, with its source."""
        star = next(iter(self.land.ranking[-1:]), None)
        return f'★ {self.t("most-active")}, <a href="{_url(star["url"])}">{_(self.say(star["period"]))}, {_(self.by(star["source"]))}</a>' if star and any(g["most_active"] for g in self.table) else ""

    def group_rows(self):
        """One table row a group, for the landscape and for the guide."""
        rows = ""
        for g in self.table:
            nums = [n for n in g["numbers"] if n != g["group"]]
            fresh = g["fresh"][0] if g["fresh"] else None
            last = next(r for r in reversed(self.rows) if g["group"] in r["groups"])
            tools = "".join(f'<a href="{_url(self.tool_from[(g["group"], t)][1])}">{_(t)}</a> ' for t in g["tools"] if (g["group"], t) in self.tool_from)
            sure = f'; {self.say(g["words"]) if g["words"] else self.t("sure-" + g["sure"])}' if g["sure"] else ""
            who = f'<a href="{_url(g["url"])}">{_(_cap(self.say(g["service"])))}</a><span class="s">{_(self.by(g["by"]) + sure)}</span>' if g["service"] else self.t('not-stated')
            goal = _cap(", ".join(self.say(x) for x in g["goal"].split(", "))) if g["goal"] else self.t('not-known')
            tags = (f'<span class="tag on" data-day="{g["seen"]}">{self.t('active-this-week')}</span>' if g["week"] else "") + (f'<span class="tag" data-day="{fresh["date"]}">{self.t('new-ttp')}</span>' if g["new_ttp"] else "")
            new = f'<span class="s"><b>{self.t('new')}:</b> <a href="{_url(fresh["url"])}">{_(self.say(fresh["what"]))}</a></span>' if fresh and g["new_ttp"] else ""
            rows += f'''<tr data-name="{_(self.name(g['group']))}" data-family="{g['family']}" data-hits="{' '.join(g['hits'])}" data-via="{' '.join(g['hits'])}" data-ways="{' '.join(g['ways'])}" data-seen="{g['seen']}" data-also="{_(' '.join(sorted(self.also.get(g['group'], []))))}">
<th scope="row"><b>{"★ " if g["most_active"] else ""}{_(self.name(g["group"]))}</b><span class="s">{", ".join(_(n) + (" " + self.mark(self.same[n]) if n in self.same else "") for n in nums)}</span>{tags}</th>
<td data-l="{self.t('how-it-gets-in')}">{_(self.say(g["path"])) or self.t('not-described-yet')}{f'<span class="s">{self.relatives(g["group"])}</span>' if g["group"] in self.kin else ""}{new}{f'<details><summary>{self.t('tools')}: {len(g["tools"])}</summary>{tools}</details>' if tools else ""}{f'<a class="s" href="{self.link("techniques")}?who={_(self.name(g["group"]))}">{self.t("base-techniques")}</a>' if g["group"] in self.heated else ""}</td>
<td data-l="{self.t('goes-after')}"><b class="own" hidden>{self.t('names-your-type')}</b>{self.whom(g)}<span class="s">{self.t('wants')}: {_(goal)}</span></td>
<td data-l="{self.t('who-is-behind-it')}">{who}</td>
<td data-l="{self.t('last-report')}"><a href="{_url(g['last_url'])}">{self.day(g['last'])}</a><span class="s">{_(self.by(self.source(last)))}{f'; {self.t('attacks-until')} {self.day(g["seen"])}' if g["seen"] != g["last"] else ""}</span>{f'<span class="warn">{_(self.say(g["warn"]))}</span>' if g["warn"] else ""}</td></tr>
'''
        return rows

    def whom(self, g):
        """The fields that reports name as targets, each with its report."""
        fields = [_(self.say(self.land.sectors[h])) if h == "any" else f'<a href="{_url(g["victims"][h]["url"])}" title="{_(g["victims"][h]["words"])}">{_(self.say(self.land.sectors[h]))}</a>' for h in g["hits"]]
        return ", ".join(fields) or self.t("no-victims")

    def group_head(self):
        return ''.join(f'<th scope="col" style="width:{w}">{t}</th>' for w, t in (("19%", self.t('group')), ("34%", self.t('how-it-gets-in')), ("20%", self.t('goes-after')), ("14%", self.t('who-is-behind-it')), ("13%", self.t('last-report'))))

    def groups(self):
        here, rows = [g["family"] for g in self.table], self.group_rows()
        option = lambda k, t: f'<option value="{k}">{_(t)}</option>'
        orgs = option("all", self.t('all-groups')) + option("any", self.t('typical-organisation')) + "".join(option(k, self.say(v)) for k, v in self.land.sectors.items() if k != "any")
        fams = option("all", self.t('anyone')) + "".join(option(k, f"{self.say(v)} ({here.count(k)})") for k, v in self.land.clusters.families.items() if k in here)
        when = "".join(f'<button type="button" data-days="{d}" aria-pressed="{str(d > 9999).lower()}">{t} <span></span></button>' for d, t in ((99999, self.t('any-time')), (7, self.t('last-week')), (30, self.t('last-30-days'))))
        reset = lambda t: f'<button type="button" class="link reset">{t}</button>'
        body = self.top(self.t('threat-landscape'), self.t('landscape-intro'))
        body += f'''<section class="w">{self.made()}{self.known()}<div class="tools"><label for="org">{self.t('your-organisation')}<select id="org">{orgs}</select></label>
<label for="by">{self.t('who-is-behind-it')}<select id="by">{fams}</select></label>
<div class="when" role="group" aria-label="{self.t('when-it-was-last-seen')}">{when}</div>
<label for="find">{self.t('find-group')}<input id="find" type="search" placeholder="{self.example("groups")}"></label>
<span class="count" id="count" aria-live="polite" data-form="{self.t('n-of-all-groups')}"></span></div>
<p class="text" id="typical" hidden>{self.t('typical-note')}</p>
<p class="text" id="chosen" hidden>{self.t('chosen-note')}</p>
{f'<p class="s">{self.starred()}</p>' if self.starred() else ""}{self.mark_legend(self.table)}<table class="t" id="list"><thead><tr>{self.group_head()}</tr></thead>
<tbody>
{rows}</tbody></table>
<p class="text" id="quiet" hidden>{self.t('quiet-period')} {reset(self.t('show-all-groups'))}</p>
<p class="text" id="missed" hidden><b>{self.t('filters-hide')}</b> <span id="missed-names"></span>. {reset(self.t('remove-the-filters'))}</p>
<p class="text" id="none" hidden>{self.t('no-match-note')}</p>
<details id="away" hidden><summary><b>{self.t('left-out')}: <span id="away-n"></span></b></summary><p class="text"><span id="away-names"></span>. {self.t('left-out-note')}</p></details>
<p class="text">{self.t('tags-note')}</p></section>
'''
        if self.older:
            lines = "".join(f"<p><b>{_(self.say(v))}:</b> " + "; ".join(f'<a href="{_url(c["url"])}">{", ".join(c["numbers"])}</a> {_(c["name"] if self.lang == "en" else c["uk"])}' + (f", {self.day(c['seen'])}" if c["seen"] else "") for c in self.older if c["family"] == k) + "</p>"
                            for k, v in self.land.clusters.families.items() if any(c["family"] == k for c in self.older))
            body += f'<section class="w"><h2>{self.t('older-clusters')}</h2><div class="text">{lines}</div></section>\n'
        if self.elsewhere:
            lines = "".join(f'<tr><th scope="row" style="width:21%"><b>{_(e["name"])}</b></th><td>{_(self.say(e["what"]))}</td><td style="width:21%"><a href="{_url(e["url"])}">{_(self.by(e["source"]))}, {self.day(e["date"].isoformat())}</a></td></tr>\n' for e in self.elsewhere)
            body += f'<section class="w"><h2>{self.t('not-here-yet')}</h2><p class="text">{self.t('not-here-yet-note')}</p><table class="t"><tbody>{lines}</tbody></table></section>\n'
        return self.shell("groups", self.t('threat-landscape'), body)

    def link_page(self):
        rows = ""
        for r in sorted(self.links, key=lambda r: (relations.KINDS.index(r["link"]), r["to"], r["from"])):
            note = f'<span class="s">{_(self.say(r["note"]))}</span>' if r["note"] else ""
            second = f' <a href="{_url(r["confirmed"])}">{self.t('confirmed-here')}</a>' if r["confirmed"] else ""
            rows += f'<tr><th scope="row"><b>{_(self.name(r["from"]))}</b> {self.t("link " + r["link"])} <b>{_(self.name(r["to"]))}</b></th><td data-l="{self.t('rating')}"><span class="rate">{r["rating"]}</span></td><td><a href="{_url(r["url"])}">{_(self.by(r["by"]))}, {self.day(r["date"])}</a>{second}{note}</td></tr>\n'
        used = "ABCF1234" + "".join(r["rating"] for r in self.links)         # the rare marks are explained only if a link has one
        letters = [(k, self.t(f"letter-{k.lower()}")) for k in "ABCDEF" if k in used]
        numbers = [(k, self.t(f"number-{k}")) for k in "123456" if k in used]
        scale = lambda title, items: f'<div><h3>{title}</h3>' + "".join(f"<p><b>{k}</b> {v}</p>" for k, v in items) + "</div>"
        body = self.top(self.t('who-works-with-whom'), self.t('links-intro'))
        body += f'''<section class="w">{self.made()}<table class="t"><thead><tr><th scope="col" style="width:40%">{self.t('link-column')}</th><th scope="col" style="width:10%">{self.t('rating')}</th><th scope="col">{self.t('source-and-comment')}</th></tr></thead><tbody>
{rows}</tbody></table></section>
<section class="how"><div class="w"><div><h2>{self.t('scale-title')}</h2><p>{self.t('scale-intro')}</p></div>{scale(self.t('scale-letter'), letters)}{scale(self.t('scale-number'), numbers)}</div></section>
'''
        return self.shell("links", self.t('links-between-groups'), body)

    def _search(self, label, example, form):
        return f'<div class="tools"><label for="find">{label}<input id="find" type="search" placeholder="{example}"></label><span class="count" id="count" aria-live="polite" data-form="{form}"></span></div>\n'

    def report_page(self):
        rows = ""
        for r in self.reports:
            groups = ", ".join(dict.fromkeys(x for x in (r["clusters"], self.name(r["group"])) if x)).replace("; ", ", ")
            found = "; ".join(t.split(" ", 1)[0] for t in (r["ttps_mapped"] or r["ttps_stated"]).split("; ") if t)
            rows += f'<tr><td data-l="{self.t('date')}">{self.day(r["date"])}</td><th scope="row"><a href="{_url(r["url"])}" lang="{PLACE.language}"><b style="font-size:16px">{_(r["title"])}</b></a></th><td data-l="{self.t('cluster')}">{_(groups)}</td><td data-l="{self.t('tools')}">{_(r["tools"].replace("; ", ", "))}</td><td data-l="ATT&amp;CK">{_(found.replace("; ", ", "))}</td></tr>\n'
        body = self.top(self.t('team-reports'), self.t('team-reports-intro'))
        head = "".join(f'<th scope="col" style="width:{w}">{t}</th>' for w, t in (("10%", self.t('date')), ("38%", self.t('report')), ("15%", self.t('cluster')), ("20%", self.t('tools')), ("17%", "ATT&amp;CK")))
        body += f'''<section class="w"><p class="text">{self.t('team-reports-note').replace("&", "&amp;")}</p>
{self._search(self.t('find-report'), self.example("team-reports"), self.t('n-of-all'))}<table class="t" id="list"><thead><tr>{head}</tr></thead><tbody>
{rows}</tbody></table><p id="none" hidden>{self.t('nothing-here-matches')}</p></section>
'''
        return self.shell("reports", self.t('team-reports'), body)

    def lead(self):
        """The newest bulletin, whole, at the top of the front page, and under it the ones before: the site is read like a feed."""
        if not self.issues:
            return ""
        day = self.issues[-1]
        if day in self.bulletins:
            title, period, inside = self.paper(day)
        else:
            title, sections = self.briefs[day][self.lang]
            title, _comma, period = title.partition(", ")
            title, period = _(title), _(period)
            inside = f'<div class="b">{self.sections(sections)}</div>'
        return f'''<div class="w top"><h1>{title}</h1><div><p>{period}</p><a class="go" href="feed.xml">{self.t("subscribe")}</a></div></div></div>
<div class="w paper">{inside}{self.ask(day)}{self.earlier(day)}</div>
'''

    def paper(self, day):
        """(title, period, contents and text) of a bulletin."""
        paper = self.bulletins[day][self.lang]
        toc, text = bulletin.render(paper, self.link("scales") if "scales" in self.method_shelf() else "")
        title, _comma, period = paper.title.partition(", ")
        period = f"{_(period)}. {self.t('published-on')} {self.day(day)}"
        return _(title), period, f'<nav aria-label="{self.t("contents")}"><b>{self.t("contents")}</b>{toc}</nav>{text}'

    def headlines(self, day):
        return [title for _need, title, *_rest in bulletin.news(self.bulletins[day][self.lang])] if day in self.bulletins else [heading for heading, intro, _parts in self.briefs[day][self.lang][1] if intro]

    def period(self, day):
        title = self.bulletins[day][self.lang].title if day in self.bulletins else self.briefs[day][self.lang][0]
        return title.partition(", ")[2] or title

    def earlier(self, day):
        """The issues before this one with their headlines, and a way to the rest."""
        before = [d for d in reversed(self.issues) if d < day]
        cards = "".join(f'<li><h3><a href="{self.link("brief-" + d)}">{_(self.period(d))}</a></h3>' + "".join(f"<p>{_(x)}</p>" for x in self.headlines(d)) + "</li>" for d in before[:EARLIER])
        rest = "".join(f'<li><a href="{self.link("brief-" + d)}">{_(self.period(d))}</a></li>' for d in before[EARLIER:])
        more = f'<details class="fold"><summary>{self.t("other-briefs")}</summary><ul class="lines">{rest}</ul></details>' if rest else ""
        return f'<section><h2>{self.t("earlier-briefs")}</h2><ul class="earlier">{cards}</ul>{more}</section>' if cards else ""

    def report(self, page):
        """The way to report an error, with the address of the page filled in. The front page shows the newest bulletin, so it gives the bulletin's own address, which doesn't change."""
        to = self.method["pipeline"].get("report") if self.method else None
        page = self.newest() if page == "index" and self.issues else page
        at = f"{'&' if '?' in to else '?'}page={quote(f'{self.address}/{'en/' if self.lang == 'en' else ''}{self.link(page)}', safe='')}" if to and self.address else ""
        return f'<a href="{_(to + at)}">{self.t("report-link")}</a>' if to else ""

    def ask(self, day):
        """The invitation to answer, under each bulletin."""
        to = self._goes("feedback") if self.method else None
        wrong = self.report("brief-" + day)
        wrong = f'<p class="s">{self.t("report-ask")} {wrong}</p>' if wrong else ""
        return f'<section class="ask" id="feedback"><h2>{self.t("feedback-title")}</h2><p class="text">{self.t("feedback-ask")}</p><a class="button" href="{to[0]}">{to[1]}</a><p class="s">{self.t("feedback-public")}</p>{wrong}</section>\n' if to else ""

    def others(self, day):
        rows = "".join(f'<li><a href="{self.link("brief-" + d)}">{self.day(d)}</a></li>' for d in reversed(self.issues) if d != day)
        return f'<section><h2>{self.t('other-briefs')}</h2><ul class="lines">{rows}</ul></section>' if rows else ""

    def bulletin_page(self, day):
        title, period, inside = self.paper(day)
        return self.shell("brief-" + day, self.bulletins[day][self.lang].title, self.top(title, period) + f'<div class="w paper">{inside}{self.ask(day)}{self.others(day)}</div>\n')

    def brief_page(self, day):
        title, sections = self.briefs[day][self.lang]
        body = self.top(self.t('weekly-brief'), _(title.partition(", ")[2] or title)) + '<div class="w b">'
        return self.shell("brief-" + day, title, body + self.sections(sections) + self.ask(day) + self.others(day) + "</div>\n")

    def sections(self, sections):
        """The text of a brief that the program wrote by rules."""
        body = self.for_you("for-you-brief")
        for k, (heading, intro, parts) in enumerate(sections):
            body += f'<section id="s{k}"><h2>{_(heading)}</h2>' + (f'<p class="text">{_(intro)}</p>' if intro else "")
            for question, lines in parts:
                body += (f"<h3>{_(question)}</h3>" if question else "") + "<ul data-rank>" + "".join(f'<li{self.tags(u, t)}><a href="{_url(u)}">{_(t)}</a></li>' if u else f"<li>{_(t)}</li>" for t, u in lines) + "</ul>"
            body += "</section>\n"
        return body

    def archive(self):
        rows = "".join(f'<tr{self.tags(u)}><td data-l="{self.t('published')}">{self.day(d)}</td><th scope="row"><a href="{_url(u)}">{_(self.title(t, u))}</a></th><td data-l="{self.t('source')}">{_(self.by(s))}</td><td data-l="GIR">{_(g)}</td></tr>\n' for d, s, t, u, g in self.covered)
        body = self.top(self.t('archive-title'), self.t('archive-intro'))
        body += f'''<section class="w">{self._search(self.t('archive-find'), self.example("archive"), self.t('n-of-all'))}<table class="t" id="list"><thead><tr><th scope="col" style="width:12%">{self.t('published')}</th><th scope="col" style="width:55%">{self.t('report')}</th><th scope="col">{self.t('source')}</th><th scope="col" style="width:9%">GIR</th></tr></thead><tbody>
{rows}</tbody></table><p id="none" hidden>{self.t('nothing-here-matches')}</p></section>
'''
        return self.shell("archive", self.t('archive'), body)

    def feed(self):
        """The approved briefs as RSS."""
        base = f"{self.address}/{'en/' if self.lang == 'en' else ''}"
        items = "".join(f"<item><title>{_(self.bulletins[d][self.lang].title if d in self.bulletins else self.briefs[d][self.lang][0])}</title><link>{_(base)}brief-{d}.html</link><guid>{_(base)}brief-{d}.html</guid><description>{_("; ".join(self.headlines(d)))}</description><pubDate>{datetime.fromisoformat(d):%a, %d %b %Y} 06:00:00 GMT</pubDate></item>\n" for d in self.issues[:-21:-1])
        return f'<?xml version="1.0" encoding="utf-8"?>\n<rss version="2.0"><channel><title>{_(self.set["name"][self.lang])}</title><link>{_(base)}</link><description>{self.t('weekly-briefs')}</description><language>{self.lang}</language>\n{items}</channel></rss>\n'

    def files(self):
        """{path: text} of the whole site."""
        out = {}
        for self.lang in ("uk", "en"):
            here = "en/" if self.lang == "en" else ""
            pages = {"index": self.index(), "groups": self.groups() if self.table else "", "links": self.link_page() if self.links else "", **self.guide_pages(), **self.method_pages(), "reports": self.report_page() if self.reports else "",
                     "archive": self.archive() if self.covered else "", **{f"brief-{d}": self.bulletin_page(d) if d in self.bulletins else self.brief_page(d) for d in self.issues}}
            out.update({f"{here}{name}.html": text for name, text in pages.items() if text})
            out[f"{here}feed.xml"] = self.feed()
        released = not self.preview
        out["data/groups.csv"] = self.land.sheet(self.rows, self.now, released)
        out["data/links.csv"] = self._link_sheet()
        if self.heat:
            out["data/techniques.csv"] = ttps.sheet(self.heat)
        out.update(self.method_files())
        out["data/landscape.json"] = self.land.compact(self.rows, self.now, released, older=self.older, elsewhere=self.elsewhere)
        out[".nojekyll"] = ""
        out["robots.txt"] = "User-agent: *\n" + ("Disallow: /\n" if self.preview else "Allow: /\n")
        out["README.md"] = "# " + self.set["name"]["en"] + "\n\n" + self.texts["texts"]["site-readme"]["en"] + "\n\nThe fonts have their own licenses, next to them.\n"
        return out

    def _link_sheet(self):
        buf = io.StringIO()
        write = csv.writer(buf, lineterminator="\n")
        write.writerow(["from", "link", "to", "rating", "source", "date", "url", "comment", "comment_uk"])
        write.writerows([landscape._cell(v) for v in (r["from"], r["link"], r["to"], r["rating"], r["by"], r["date"], r["url"], r["note"], self.words(r["note"]))] for r in self.links)
        return "\ufeff" + buf.getvalue()

    def write(self, folder):
        """Put the site into a folder and remove pages that are no longer part of it. A .git folder stays."""
        folder, files = Path(folder), self.files()        # a mistake must show up before anything is removed
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.iterdir():
            if old.name not in (".git", "CNAME"):
                shutil.rmtree(old) if old.is_dir() else old.unlink()
        shutil.copytree(STATIC, folder, dirs_exist_ok=True)
        if self.look.is_dir():
            shutil.copytree(self.look, folder / "look")
        for path, text in files.items():
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
        return len(files)

