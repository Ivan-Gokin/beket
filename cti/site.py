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
from urllib.parse import urlsplit

import yaml

from . import certua, landscape, language, relations
from .sources import CONFIG

STATIC = CONFIG.parent / "site"
BRIEFS = "site/briefs.json"
RUN = re.compile(r"brief/(\d{8}T\d{6}Z)\.en\.md")
PAGES = ("reports", "older")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
AIMS = {"targeted": ("Picks its victims", "Обирає жертв"), "mass": ("Attacks anyone", "Атакує всіх підряд"), "both": ("Both", "Обидва")}
LINKS = {"passes access to": "передає доступ", "works with": "працює з", "uses tools of": "бере інструменти", "part of": "частина", "overlaps with": "перетинається з",
         "resembles": "схожа на", "also numbered": "має також номер"}
SURE = {"high": ("high confidence", "висока впевненість"), "medium": ("medium confidence", "середня впевненість"), "low": ("low confidence", "низька впевненість")}
SHORT = {"Gamaredon Group": "Gamaredon"}


def settings(folder=CONFIG):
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
    return {"name": {"en": "Who attacks Ukraine", "uk": "Хто атакує Україну", **name}, "pages": pages}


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

class Site:
    def __init__(self, store, rules, now, preview=False, folder=CONFIG, address=""):
        self.store, self.now, self.preview, self.address = store, now, preview, address.rstrip("/")
        self.set, self.words = settings(folder), language.load("uk", folder)
        self.land, links, techniques = landscape.Landscape(rules, folder), relations.Links(rules, folder), certua.Techniques()
        raw = certua.saved(store)
        self.rows = self.land.rows(store, certua.for_landscape(raw, self.land, links, techniques))
        ok = lambda x: preview or x.get("reviewed")
        self.table = [g for g in self.land.table(self.rows, now) if ok(g)]
        names = {g["group"] for g in self.table}
        self.links = [r for r in links.shown if ok(r)]
        self.elsewhere = [e for e in self.land.not_here_yet(self.rows) if ok(e)]
        self.older = self.land.older(self.rows, now) if self.page_ok("older") else [c for c in self.land.older(self.rows, now) if c["reviewed"]]
        self.reports = [certua.describe(r, self.land, techniques) for r in reversed(raw)] if self.page_ok("reports") else []
        self.mine = [r for r in self.rows if names & set(r["groups"])]
        runs = approved(store)
        if preview:
            runs = {**{m[1]: "" for key in store.list("brief/") if (m := RUN.fullmatch(key))}, **runs}
        self.briefs = {}        # day: {language: brief}; the last one approved for a day wins
        for run in sorted(runs):
            pair = {lang: store.get(f"brief/{run}.{lang}.md") for lang in language.LANGUAGES}
            if all(pair.values()):
                self.briefs[f"{run[:4]}-{run[4:6]}-{run[6:8]}"] = {lang: read_brief(body.decode()) for lang, body in pair.items()}
        self.covered = self._covered({f"{r[:4]}-{r[4:6]}-{r[6:8]}" for r in runs})
        self.tool_from = {(g, t): (r["date"], r["url"]) for r in self.rows for t in r["tools"] for g in r["groups"]}
        self.also = {}
        for key, groups in rules.names.items():
            for g in groups:
                self.also.setdefault(g, set()).add(key)

    def page_ok(self, name):
        return self.preview or name in self.set["pages"]

    def _covered(self, days):
        """Every report that an approved brief linked to or that stands behind an approved group, newest first. This list never shrinks by itself."""
        out = {r["url"]: (r["date"], self.source(r), r["title"], r["url"], "GIR-1") for r in self.mine}
        for r in csv.DictReader(io.StringIO((self.store.get("brief/links.csv") or b"").decode())):
            if r["brief"] in days:
                out.setdefault(r["url"], (r["published"], _host(r["url"]), r["title"], r["url"], r["requirement"]))
        return sorted(out.values(), key=lambda r: (r[0], r[2]), reverse=True)

    @staticmethod
    def source(row):
        return _host(row["url"]) if row["run"] else row["source"]        # the pipeline knows a source by its short id only

    def empty(self):
        return not (self.table or self.briefs)

    # ---------- wording ----------

    def tr(self, en, uk):
        return en if self.lang == "en" else uk

    def say(self, phrase):
        return phrase if self.lang == "en" else self.words(phrase)

    def by(self, source):
        """A source's name, with "through The Record" in Ukrainian too."""
        if self.lang == "en" or self.words(source) != source:
            return self.say(source)
        return re.sub(r"SSSCIP", "Держспецзв'язку", re.sub(r",? through ", ", за ", source).replace(" and ", " і "))

    def day(self, iso):
        p = [int(x) for x in iso.split("-")] if iso else []
        if self.lang == "uk":
            return ".".join(f"{x:02d}" for x in reversed(p))
        return " ".join([str(x) for x in p[2:]] + [MONTHS[m - 1] for m in p[1:2]] + [str(y) for y in p[:1]])

    def name(self, group):
        if group.endswith(" campaign"):
            return self.tr(group, "Кампанія " + group[:-9])
        return SHORT.get(group, group)

    # ---------- shared parts ----------

    def link(self, page):
        return page + ".html"

    def shell(self, page, title, body, hot=False):
        other = "uk" if self.lang == "en" else "en"
        up = "../" if self.lang == "en" else ""
        there = lambda lang: ("../" if self.lang == "en" else "en/") + self.link(page) if lang == other else self.link(page)
        menu = [("groups", self.tr("Threat landscape", "Ландшафт загроз"), self.table), ("links", self.tr("Links", "Зв'язки"), self.links), ("reports", self.tr("CERT-UA reports", "Звіти CERT-UA"), self.reports),
                (self.newest(), self.tr("Weekly brief", "Тижневий огляд"), self.briefs), ("archive", self.tr("Archive", "Архів"), self.covered)]
        on = lambda p: ' aria-current="page"' if p == page or p.startswith("brief-") and page.startswith("brief-") else ""
        nav = "".join(f'<a href="{self.link(p)}"{on(p)}>{t}</a>\n' for p, t, there_is in menu if there_is)
        lang = "".join(f'<span lang="{k}" aria-current="true">{t}</span>' if k == self.lang else f'<a href="{there(k)}" lang="{k}" hreflang="{k}">{t}</a>' for k, t in (("uk", "УКР"), ("en", "EN")))
        alternate = "".join(f'<link rel="alternate" hreflang="{k}" href="{self.address}/{"en/" if k == "en" else ""}{self.link(page)}">\n' for k in language.LANGUAGES) if self.address else ""
        site = _(self.set["name"][self.lang])
        banner = f'<div class="preview"><div class="w">{self.tr("Preview. It shows everything, approved or not. Don’t publish it.", "Попередній перегляд. Тут усе, і затверджене, і ні. Не публікуйте це.")}</div></div>\n' if self.preview else ""
        newest = max((r["date"] for r in self.mine), default="")
        header = f'''<div class="bar"><header><div class="w"><a class="brand" href="{self.link('index')}">{site}</a>
<nav aria-label="{self.tr('Main', 'Головне меню')}">{nav}</nav><span class="lang">{lang}</span></div></header></div>'''
        return f'''<!doctype html>
<html lang="{self.lang}" class="nojs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self'; font-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>{_(title)}{" · " + site if page != "index" else ""}</title>
<meta name="description" content="{self.tr('Who attacks Ukraine, how they get in and whom they go after, from public reports', 'Хто атакує Україну, як проникає і на кого полює, за відкритими звітами')}">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 8 8'%3E%3Cpath fill='%23ff4a1c' d='M0 0h8v8H0z'/%3E%3Cpath d='M3 1h2v6H3z'/%3E%3C/svg%3E">
{alternate}<link rel="stylesheet" href="{up}style.css">
<link rel="alternate" type="application/rss+xml" title="{site}" href="feed.xml">
</head>
<body>
<a class="skip" href="#main">{self.tr('Skip to the content', 'До змісту')}</a>
{banner}{'<div class="hot">' + header if hot else header}
<main id="main">
{body}</main>
<footer><div class="w"><span>{self.tr("Public sources only.", "Лише відкриті джерела.")} {self.tr("Newest report", "Найновіший звіт")}: {self.day(newest)}</span>
<a href="{self.link('index')}#how">{self.tr("How it’s made", "Як це зроблено")}</a>
<a href="{up}data/groups.csv">{self.tr("Groups, CSV", "Групи, CSV")}</a><a href="{up}data/links.csv">{self.tr("Links, CSV", "Зв'язки, CSV")}</a><a href="{up}data/landscape.json">JSON</a><a href="feed.xml">RSS</a></div></footer>
<script src="{up}app.js"></script>
</body>
</html>
'''

    def top(self, title, text):
        return f'<div class="w top"><h1>{title}</h1><p>{text}</p></div>\n'

    def made(self):
        if self.preview:
            return f'<p class="note">{self.tr("Drafted with AI from the sources linked here. Some lines may not be reviewed yet.", "Підготовлено за допомогою ШІ за вказаними тут джерелами. Частину рядків людина ще не перевіряла.")}</p>\n'
        return f'<p class="note">{self.tr("Drafted with AI from the sources linked here, then read and approved by a person line by line. Open the source before you rely on a line.", "Підготовлено за допомогою ШІ за вказаними тут джерелами, а потім кожен рядок перевірила й затвердила людина. Відкрийте джерело, перш ніж покладатися на рядок.")}</p>\n'

    def newest(self):
        return "brief-" + max(self.briefs, default="")

    # ---------- pages ----------

    def index(self):
        end = self.now.year * 12 + self.now.month
        start = end - 25
        at = lambda y, m, d=1: ((y * 12 + m - start) + (d - 1) / 31) / 26 * 100
        since = f"{(start - 1) // 12}-{(start - 1) % 12 + 1:02d}"
        ticks = [(y, m) for y in range(self.now.year - 2, self.now.year + 1) for m in (1, 7) if 0 <= at(y, m) < 97]
        lanes, bars = "", "".join(f'<span class="tick" style="left:{at(y, m):.1f}%"></span>' for y, m in ticks)
        count = lambda g: sum(g["group"] in r["groups"] and r["date"] >= since for r in self.rows)
        for g in sorted((g for g in self.table if count(g)), key=lambda g: (count(g), g["last"]), reverse=True)[:20]:
            last, marks = [], ""
            for r in reversed([r for r in self.rows if g["group"] in r["groups"] and r["date"] >= since]):
                x = at(*map(int, r["date"].split("-")))
                lane = next((n for n, v in enumerate(last) if v - x >= 7), len(last))
                last[lane:lane + 1] = [x]
                label = _(f"{self.name(g['group'])}, {self.day(r['date'])}: {self.by(self.source(r))}")
                marks += f'<a class="mark" href="{_url(r["url"])}" title="{label}" aria-label="{label}" style="left:{x:.2f}%;top:{lane * 26}px"><span class="{g["aim"]}"></span></a>'
            lanes += f'<div class="lane"><b>{"★ " if g["most_active"] else ""}{_(self.name(g["group"]))}</b><div style="height:{len(last) * 26 + 4}px">{bars}{marks}</div></div>\n'
        n, reports = len(self.table), len({r["url"] for r in self.mine})
        legend = "".join(f'<span><i class="key {k}" aria-hidden="true"></i>{self.tr(*v)}</span>' for k, v in AIMS.items())
        axis = "".join(f'<span style="left:{at(y, m):.1f}%">{y if m == 1 else self.tr("July", "липень")}</span>' for y, m in ticks)
        title = self.tr(f"{n} {'group' if n == 1 else 'groups'}, {reports} {'report' if reports == 1 else 'reports'} on attacks", f"{n} {_many(n, 'група', 'групи', 'груп')}, {reports} {_many(reports, 'звіт', 'звіти', 'звітів')} про атаки")
        body = self.top(title, self.tr("One mark is one public report that names the group. Left to right is time. Press a mark to open its report.", "Одна позначка - один відкритий звіт, де названо групу. Зліва направо йде час. Натисніть позначку, щоб відкрити звіт."))
        star = next(iter(self.land.ranking[-1:]), None)
        marked = f'<span style="display:block">★ {self.tr("most active", "найактивніші")}, <a href="{_url(star["url"])}">{_(self.say(star["period"]))}, {_(self.by(star["source"]))}</a></span>' if star and any(g["most_active"] for g in self.table) else ""
        body += f'''<section class="w"><div class="legend">{legend}{marked}</div>
{lanes}<div class="lane axis"><b></b><div>{axis}</div></div>
<p class="text">{self.tr("A gap means our list has no report, not that the group stopped.", "Проміжок означає, що в нашому списку немає звіту, а не що група зупинилася.")} <a href="{self.link('groups')}"><b>{self.tr("How they get in and whom they go after", "Як вони проникають і на кого полюють")}</b></a></p></section></div>
''' if self.table else "</div>\n"
        if self.briefs:
            title, sections = self.briefs[max(self.briefs)][self.lang]
            asks = "".join(f'<p class="q"><a href="{self.link(self.newest())}#s{k}">{_(h)}</a></p>' for k, (h, intro, _parts) in enumerate(sections) if intro)
            body += f'<section class="w"><div class="black"><h2>{self.tr("Weekly brief", "Тижневий огляд")}</h2><p>{_(title)}</p>{asks}<a class="button" href="{self.link(self.newest())}">{self.tr("Read the brief", "Читати огляд")}</a></div></section>\n'
        body += f'''<section id="how" class="how"><div class="w"><h2>{self.tr("How the site is made", "Як зроблено сайт")}</h2>
<p><b>{self.tr("Collected by fixed rules.", "Збирають фіксовані правила.")}</b> {self.tr("A program reads public feeds and drafts one brief a week. It counts a report as an attack only if Ukraine is the target, not just mentioned.", "Програма читає відкриті джерела й раз на тиждень готує один огляд. Звіт зараховано як атаку, лише якщо Україна є ціллю, а не просто згадана.")}</p>
<p><b>{self.tr("Approved by a person.", "Затверджує людина.")}</b> {self.tr("The descriptions of groups and links were drafted with AI. Nothing gets here until a person has read it and approved it, and the same goes for each brief.", "Описи груп і зв'язків підготовлено за допомогою ШІ. Сюди ніщо не потрапляє, доки людина не прочитає й не затвердить, і кожен огляд теж.")}</p>
<p><b>{self.tr("No tracking.", "Без стеження.")}</b> {self.tr("The site sets no cookies and loads nothing from other sites.", "Сайт не ставить файлів cookie й нічого не завантажує з інших сайтів.")}</p></div></section>
'''
        return self.shell("index", self.set["name"][self.lang], body, hot=True)

    def groups(self):
        here, rows, out = [g["family"] for g in self.table], "", self.tr
        for g in self.table:
            nums = [n for n in g["numbers"] if n != g["group"]]
            fresh = g["fresh"][0] if g["fresh"] else None
            last = next(r for r in reversed(self.rows) if g["group"] in r["groups"])
            tools = "".join(f'<a href="{_url(self.tool_from[(g["group"], t)][1])}">{_(t)}</a> ' for t in g["tools"] if (g["group"], t) in self.tool_from)
            sure = f'; {self.say(g["words"]) if g["words"] else out(*SURE[g["sure"]])}' if g["sure"] else ""
            who = f'<a href="{_url(g["url"])}">{_(_cap(self.say(g["service"])))}</a><span class="s">{_(self.by(g["by"]) + sure)}</span>' if g["service"] else out("Not stated", "Не вказано")
            goal = _cap(", ".join(self.say(x) for x in g["goal"].split(", "))) if g["goal"] else out("Not known", "Невідомо")
            tags = (f'<span class="tag on" data-day="{g["seen"]}">{out("Active this week", "Активна цього тижня")}</span>' if g["week"] else "") + (f'<span class="tag" data-day="{fresh["date"]}">{out("New TTP", "Нова TTP")}</span>' if g["new_ttp"] else "")
            new = f'<span class="s"><b>{out("New", "Нове")}:</b> <a href="{_url(fresh["url"])}">{_(self.say(fresh["what"]))}</a></span>' if fresh and g["new_ttp"] else ""
            rows += f'''<tr data-name="{_(self.name(g['group']))}" data-family="{g['family']}" data-hits="{' '.join(g['hits'])}" data-seen="{g['seen']}" data-also="{_(' '.join(sorted(self.also.get(g['group'], []))))}">
<th scope="row"><b>{"★ " if g["most_active"] else ""}{_(self.name(g["group"]))}</b><span class="s">{_(', '.join(nums))}</span>{tags}</th>
<td data-l="{out('How it gets in', 'Як проникає')}">{_(self.say(g["path"])) or out("Not described yet", "Ще не описано")}{new}{f'<details><summary>{out("Tools", "Інструменти")}: {len(g["tools"])}</summary>{tools}</details>' if tools else ""}</td>
<td data-l="{out('Goes after', 'На кого полює')}"><b class="own" hidden>{out("Names your type. ", "Названо ваш тип. ")}</b>{_(', '.join(self.say(self.land.sectors[h]) for h in g["hits"]))}{out(" (probably)", " (імовірно)") if g["probably"] else ""}<span class="s">{out("Wants", "Мета")}: {_(goal)}</span></td>
<td data-l="{out('Who is behind it', 'Хто за нею стоїть')}">{who}</td>
<td data-l="{out('Last report', 'Останній звіт')}"><a href="{_url(g['last_url'])}">{self.day(g['last'])}</a><span class="s">{_(self.by(self.source(last)))}{f'; {out("attacks until", "атаки до")} {self.day(g["seen"])}' if g["seen"] != g["last"] else ""}</span>{f'<span class="warn">{_(self.say(g["warn"]))}</span>' if g["warn"] else ""}</td></tr>
'''
        option = lambda k, t: f'<option value="{k}">{_(t)}</option>'
        orgs = option("all", out("All groups", "Усі групи")) + option("any", out("Typical organisation", "Типова організація")) + "".join(option(k, self.say(v)) for k, v in self.land.sectors.items() if k != "any")
        fams = option("all", out("Anyone", "Будь-хто")) + "".join(option(k, f"{self.say(v)} ({here.count(k)})") for k, v in self.land.clusters.families.items() if k in here)
        when = "".join(f'<button type="button" data-days="{d}" aria-pressed="{str(d > 9999).lower()}">{t} <span></span></button>' for d, t in ((99999, out("Any time", "Увесь час")), (7, out("Last week", "Останній тиждень")), (30, out("Last 30 days", "Останні 30 днів"))))
        reset = lambda t: f'<button type="button" class="link reset">{t}</button>'
        body = self.top(out("Threat landscape", "Ландшафт загроз"), out("Who attacks Ukraine and how they get in. Choose your organisation to see who could come for you, or look at last week only.", "Хто атакує Україну і як проникає. Оберіть свою організацію, щоб побачити, хто може прийти по вас, або подивіться лише останній тиждень."))
        body += f'''<section class="w">{self.made()}<div class="tools"><label for="org">{out("Your organisation", "Ваша організація")}<select id="org">{orgs}</select></label>
<label for="by">{out("Who is behind it", "Хто за нею стоїть")}<select id="by">{fams}</select></label>
<div class="when" role="group" aria-label="{out('When it was last seen', 'Коли бачили востаннє')}">{when}</div>
<label for="find">{out("Find a group, tool or method", "Знайти групу, інструмент чи спосіб")}<input id="find" type="search" placeholder="Remcos"></label>
<span class="count" id="count" aria-live="polite" data-form="{out('{n} of {all} groups', '{n} з {all} груп')}"></span></div>
<p class="text" id="typical" hidden>{out("<b>For an ordinary office with email, accounting and phones.</b> These groups attack anyone, whatever the organisation does.", "<b>Для звичайного офісу з поштою, бухгалтерією й телефонами.</b> Ці групи атакують усіх, хоч би чим займалася організація.")}</p>
<p class="text" id="chosen" hidden>{out("<b>First come the groups that reports tie to your type of organisation,</b> then those that attack anyone.", "<b>Спершу йдуть групи, які звіти пов'язують із вашим типом організації,</b> потім ті, що атакують усіх.")}</p>
<table class="t" id="list"><thead><tr>{''.join(f'<th scope="col" style="width:{w}">{t}</th>' for w, t in (("19%", out("Group", "Група")), ("34%", out("How it gets in", "Як проникає")), ("20%", out("Goes after", "На кого полює")), ("14%", out("Who is behind it", "Хто за нею стоїть")), ("13%", out("Last report", "Останній звіт"))))}</tr></thead>
<tbody>
{rows}</tbody></table>
<p class="text" id="quiet" hidden>{out("No report in our list describes such attacks in this period. That doesn’t mean there were none.", "У нашому списку немає звітів про такі атаки за цей період. Це не означає, що атак не було.")} {reset(out("Show all groups", "Показати всі групи"))}</p>
<p class="text" id="missed" hidden><b>{out("Your filters hide a match:", "Ваші фільтри приховали збіг:")}</b> <span id="missed-names"></span>. {reset(out("Remove the filters", "Прибрати фільтри"))}</p>
<p class="text" id="none" hidden>{out("No group in this table matches. That doesn’t mean nobody uses it: we don’t list every tool that reports name.", "У цій таблиці збігів немає. Це не означає, що цим ніхто не користується: ми вносимо не кожен названий у звітах інструмент.")}</p>
<details id="away" hidden><summary><b>{out("Left out for your organisation", "Не показано для вашої організації")}: <span id="away-n"></span></b></summary><p class="text"><span id="away-names"></span>. {out("No report in our list says they go after organisations like yours. That lowers the odds but doesn’t rule them out.", "Жоден звіт у нашому списку не каже, що вони атакують такі організації, як ваша. Це зменшує ймовірність, але не виключає атаки.")}</p></details>
<p class="text">{out("<b>Active this week:</b> the attacks themselves were seen in the last 7 days, not only the report. <b>New TTP:</b> a way of attacking or a tool that this group wasn’t known for. A campaign is a series of attacks that nobody has tied to a known group.", "<b>Активна цього тижня:</b> самі атаки бачили за останні 7 днів, а не лише звіт про них. <b>Нова TTP:</b> спосіб атаки або інструмент, якого за групою раніше не знали. Кампанія - це серія атак, яку ніхто не пов'язав із відомою групою.")}</p></section>
'''
        if self.older:
            lines = "".join(f"<p><b>{_(self.say(v))}:</b> " + "; ".join(f'<a href="{_url(c["url"])}">{", ".join(c["uac"])}</a> {_(c["name"] if self.lang == "en" else c["uk"])}' + (f", {self.day(c['seen'])}" if c["seen"] else "") for c in self.older if c["family"] == k) + "</p>"
                            for k, v in self.land.clusters.families.items() if any(c["family"] == k for c in self.older))
            body += f'<section class="w"><h2>{out("Older clusters without a recent report", "Старіші кластери без свіжих звітів")}</h2><div class="text">{lines}</div></section>\n'
        if self.elsewhere:
            lines = "".join(f'<tr><th scope="row" style="width:21%"><b>{_(e["name"])}</b></th><td>{_(self.say(e["what"]))}</td><td style="width:21%"><a href="{_url(e["url"])}">{_(self.by(e["source"]))}, {self.day(e["date"].isoformat())}</a></td></tr>\n' for e in self.elsewhere)
            body += f'<section class="w"><h2>{out("Not reported in Ukraine yet, but could work here", "В Україні ще не описано, але може спрацювати й тут")}</h2><p class="text">{out("Our list has no Ukrainian report on these. That doesn’t mean they never happened here.", "У нашому списку немає звітів про них в Україні. Це не означає, що їх тут не було.")}</p><table class="t"><tbody>{lines}</tbody></table></section>\n'
        return self.shell("groups", out("Threat landscape", "Ландшафт загроз"), body)

    def link_page(self):
        out, rows = self.tr, ""
        for r in sorted(self.links, key=lambda r: (list(LINKS).index(r["link"]), r["to"], r["from"])):
            note = f'<span class="s">{_(self.say(r["note"]))}</span>' if r["note"] else ""
            second = f' <a href="{_url(r["confirmed"])}">{out("Confirmed here", "Підтверджено тут")}</a>' if r["confirmed"] else ""
            rows += f'<tr><th scope="row"><b>{_(self.name(r["from"]))}</b> {out(r["link"], LINKS[r["link"]])} <b>{_(self.name(r["to"]))}</b></th><td data-l="{out("Rating", "Оцінка")}"><span class="rate">{r["rating"]}</span></td><td><a href="{_url(r["url"])}">{_(self.by(r["by"]))}, {self.day(r["date"])}</a>{second}{note}</td></tr>\n'
        letters = (("A", out("Reliable: official Ukrainian teams", "Надійне: офіційні українські команди")), ("B", out("Usually reliable: long-standing vendors, such as ESET", "Зазвичай надійне: вендори з багаторічною репутацією, як-от ESET")),
                   ("C", out("Fairly reliable: read in the press, not in the original", "Досить надійне: прочитано в пресі, а не в оригіналі")), ("F", out("Can’t be judged yet", "Ще не можна оцінити")))
        numbers = (("1", out("Confirmed by a second, independent source", "Підтверджено другим, незалежним джерелом")), ("2", out("Probably true: stated as fact or with high confidence", "Імовірно, правда: названо фактом або з високою впевненістю")),
                   ("3", out("Possibly true: medium confidence", "Можливо, правда: середня впевненість")), ("4", out("Doubtful: low confidence", "Сумнівно: низька впевненість")))
        scale = lambda title, items: f'<div><h3>{title}</h3>' + "".join(f"<p><b>{k}</b> {v}</p>" for k, v in items) + "</div>"
        body = self.top(out("Who works with whom", "Хто з ким працює"), out("Some groups break in, others use the way in. So a “minor” intrusion can be the warning before a destructive one.", "Одні групи проникають, інші користуються цим доступом. Тож \"дрібне\" проникнення може бути попередженням перед руйнівною атакою."))
        body += f'''<section class="w">{self.made()}<table class="t"><thead><tr><th scope="col" style="width:40%">{out("Link", "Зв'язок")}</th><th scope="col" style="width:10%">{out("Rating", "Оцінка")}</th><th scope="col">{out("Source and comment", "Джерело й коментар")}</th></tr></thead><tbody>
{rows}</tbody></table></section>
<section class="how"><div class="w"><div><h2>{out("How to read B2", "Як читати B2")}</h2><p>{out("The Admiralty scale rates two things apart: the source and the claim. A program sets the marks by fixed rules, and a person can overrule them.", "Адміралтейська шкала окремо оцінює джерело і твердження. Оцінки ставить програма за сталими правилами, а людина може їх змінити.")}</p></div>{scale(out("Letter: the source", "Літера: джерело"), letters)}{scale(out("Number: the claim", "Цифра: твердження"), numbers)}</div></section>
'''
        return self.shell("links", out("Links between groups", "Зв'язки між групами"), body)

    def _search(self, label, example, form):
        return f'<div class="tools"><label for="find">{label}<input id="find" type="search" placeholder="{example}"></label><span class="count" id="count" aria-live="polite" data-form="{form}"></span></div>\n'

    def report_page(self):
        out, rows = self.tr, ""
        for r in self.reports:
            groups = ", ".join(dict.fromkeys(x for x in (r["uac"], self.name(r["group"])) if x)).replace("; ", ", ")
            found = "; ".join(t.split(" ", 1)[0] for t in (r["ttps_mapped"] or r["ttps_stated"]).split("; ") if t)
            rows += f'<tr><td data-l="{out("Date", "Дата")}">{self.day(r["date"])}</td><th scope="row"><a href="{_url(r["url"])}" lang="uk"><b style="font-size:16px">{_(r["title"])}</b></a></th><td data-l="{out("Cluster", "Кластер")}">{_(groups)}</td><td data-l="{out("Tools", "Інструменти")}">{_(r["tools"].replace("; ", ", "))}</td><td data-l="ATT&amp;CK">{_(found.replace("; ", ", "))}</td></tr>\n'
        body = self.top(out("CERT-UA reports", "Звіти CERT-UA"), out("Ukraine’s response team writes about clusters it numbers itself, from UAC-0001 up. Here they are in one table.", "Команда реагування України пише про кластери, які сама нумерує, від UAC-0001. Тут вони в одній таблиці."))
        head = "".join(f'<th scope="col" style="width:{w}">{t}</th>' for w, t in (("10%", out("Date", "Дата")), ("38%", out("Report", "Звіт")), ("15%", out("Cluster", "Кластер")), ("20%", out("Tools", "Інструменти")), ("17%", "ATT&amp;CK")))
        body += f'''<section class="w"><p class="text">{out("Reports open on CERT-UA’s site. This table holds only facts about them, not their text. Tools and ATT&CK techniques were found by word rules, so don’t build detections on them.", "Звіти відкриваються на сайті CERT-UA. У таблиці лише факти про них, без тексту. Інструменти й техніки ATT&CK знайдено за правилами пошуку слів, тож не будуйте на них виявлення.").replace("&", "&amp;")}</p>
{self._search(out("Find a cluster, a tool or a word", "Знайти кластер, інструмент чи слово"), "UAC-0099", out("{n} of {all}", "{n} із {all}"))}<table class="t" id="list"><thead><tr>{head}</tr></thead><tbody>
{rows}</tbody></table><p id="none" hidden>{out("Nothing here matches.", "Тут збігів немає.")}</p></section>
'''
        return self.shell("reports", out("CERT-UA reports", "Звіти CERT-UA"), body)

    def brief_page(self, day):
        title, sections = self.briefs[day][self.lang]
        body = self.top(self.tr("Weekly brief", "Тижневий огляд"), _(title.partition(", ")[2] or title)) + '<div class="w b">'
        for k, (heading, intro, parts) in enumerate(sections):
            body += f'<section id="s{k}"><h2>{_(heading)}</h2>' + (f'<p class="text">{_(intro)}</p>' if intro else "")
            for question, lines in parts:
                body += (f"<h3>{_(question)}</h3>" if question else "") + "<ul>" + "".join(f'<li><a href="{_url(u)}">{_(t)}</a></li>' if u else f"<li>{_(t)}</li>" for t, u in lines) + "</ul>"
            body += "</section>\n"
        others = "".join(f'<li><a href="{self.link("brief-" + d)}">{self.day(d)}</a></li>' for d in sorted(self.briefs, reverse=True) if d != day)
        return self.shell("brief-" + day, title, body + (f'<section><h2>{self.tr("Other briefs", "Інші огляди")}</h2><ul>{others}</ul></section>' if others else "") + "</div>\n")

    def archive(self):
        out = self.tr
        rows = "".join(f'<tr><td data-l="{out("Published", "Дата")}">{self.day(d)}</td><th scope="row"><a href="{_url(u)}">{_(t or _host(u))}</a></th><td data-l="{out("Source", "Джерело")}">{_(self.by(s))}</td><td data-l="GIR">{_(g)}</td></tr>\n' for d, s, t, u, g in self.covered)
        body = self.top(out("Everything we covered", "Усе, про що ми писали"), out("Every report behind this site. Newest first; nothing leaves this list.", "Кожен звіт, на який спирається сайт. Спершу нові; зі списку нічого не зникає."))
        body += f'''<section class="w">{self._search(out("Did we cover it?", "Чи писали ми про це?"), "FortiMail", out("{n} of {all}", "{n} із {all}"))}<table class="t" id="list"><thead><tr><th scope="col" style="width:12%">{out("Published", "Дата")}</th><th scope="col" style="width:55%">{out("Report", "Звіт")}</th><th scope="col">{out("Source", "Джерело")}</th><th scope="col" style="width:9%">GIR</th></tr></thead><tbody>
{rows}</tbody></table><p id="none" hidden>{out("Nothing here matches.", "Тут збігів немає.")}</p></section>
'''
        return self.shell("archive", out("Archive", "Архів"), body)

    def feed(self):
        """The approved briefs as RSS."""
        base = f"{self.address}/{'en/' if self.lang == 'en' else ''}"
        items = "".join(f"<item><title>{_(self.briefs[d][self.lang][0])}</title><link>{_(base)}brief-{d}.html</link><guid>{_(base)}brief-{d}.html</guid><pubDate>{datetime.fromisoformat(d):%a, %d %b %Y} 06:00:00 GMT</pubDate></item>\n" for d in sorted(self.briefs, reverse=True)[:20])
        return f'<?xml version="1.0" encoding="utf-8"?>\n<rss version="2.0"><channel><title>{_(self.set["name"][self.lang])}</title><link>{_(base)}</link><description>{self.tr("Weekly briefs", "Тижневі огляди")}</description><language>{self.lang}</language>\n{items}</channel></rss>\n'

    def files(self):
        """{path: text} of the whole site."""
        out = {}
        for self.lang in ("uk", "en"):
            here = "en/" if self.lang == "en" else ""
            pages = {"index": self.index(), "groups": self.groups() if self.table else "", "links": self.link_page() if self.links else "", "reports": self.report_page() if self.reports else "",
                     "archive": self.archive() if self.covered else "", **{f"brief-{d}": self.brief_page(d) for d in self.briefs}}
            out.update({f"{here}{name}.html": text for name, text in pages.items() if text})
            out[f"{here}feed.xml"] = self.feed()
        released = not self.preview
        out["data/groups.csv"] = self.land.sheet(self.rows, self.now, released)
        out["data/links.csv"] = self._link_sheet()
        out["data/landscape.json"] = self.land.compact(self.rows, self.now, released, older=self.older, elsewhere=self.elsewhere)
        out[".nojekyll"] = ""
        out["robots.txt"] = "User-agent: *\n" + ("Disallow: /\n" if self.preview else "Allow: /\n")
        out["README.md"] = "# " + self.set["name"]["en"] + "\n\nThe pages of the site, written by a program. Changes made here are overwritten.\n\nThe Fira Sans fonts have their own license, see `fonts/LICENSE`.\n"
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
        for path, text in files.items():
            (folder / path).parent.mkdir(parents=True, exist_ok=True)
            (folder / path).write_text(text, "utf-8")
        return len(files)


def _(text):
    return html.escape(str(text), quote=True)


def _url(address):
    return _(address) if re.match(r"https?://", str(address)) else "#"


def _host(address):
    return (urlsplit(address).hostname or "").removeprefix("www.")


def _cap(text):
    return text[:1].upper() + text[1:]


def _many(n, one, few, many):
    return one if n % 10 == 1 and n % 100 != 11 else few if n % 10 in (2, 3, 4) and n % 100 // 10 != 1 else many
