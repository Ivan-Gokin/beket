"""The pages that start from the reader: who you are, who attacks you, what to watch for, which reports to read first. And the knowledge base.

Everything stands in the page as plain text. site/profile.js sorts it for the organisation the reader chose, in the reader's browser; nothing is sent anywhere."""
import html
import re
from datetime import timedelta
from urllib.parse import urlsplit

from . import topics
from .landscape import _fold

MOST = 60           # reports on the last step
FLAWS = "GIR-2"


class Guide:
    """The part of site.Site that builds these pages."""

    def prepare(self, rules, folder):
        shown = {g["group"]: g for g in self.table}
        self.users = {}         # tool: {group: where it is said}
        names = {_fold(n): t["name"] for t in self.base.tools for n in (t["name"], *t["also"])}
        for c in self.land.clusters.all:
            group = self.land.clusters.group[c["numbers"][0]]
            for tool in c["public"] if group in shown else ():
                if _fold(tool) in names:
                    self.users.setdefault(names[_fold(tool)], {})[group] = c["url"]
        for r in self.rows:
            for tool in r["tools"] if len(r["groups"]) == 1 and r["groups"][0] in shown else ():
                if _fold(tool) in names:
                    self.users.setdefault(names[_fold(tool)], {})[r["groups"][0]] = r["url"]
        if unknown := {w for g in self.table for w in g["ways"]} - {w["key"] for w in self.base.ways}:
            raise SystemExit(f"landscape.yaml: {', '.join(sorted(unknown))} is not in ways.yaml")
        more = [(g, []) for g in shown] + [(self.land.clusters.group[c["numbers"][0]], c["numbers"]) for c in self.land.clusters.all]
        self.directory = topics.directory(self.store, folder, [(name, [n for n in also if n != name]) for name, also in more]) if self.page_ok("names") else []
        here = set(shown) | set(self.land.clusters.group.values())
        for g in self.directory:
            g["own"] = g["name"] in here
        self.rules = self.base.shown() if self.page_ok("watch") else []
        self.kind_of = {name: key for key, name in self.needs.keys.items()}

    def shelf(self):
        """The pages of the knowledge base that have something to show."""
        there = {"names": self.directory, "tools": self.page_ok("tools"), "watch": self.rules, "links": self.links, "reports": self.reports}
        return [page for page, content in there.items() if content]

    def guide_pages(self):
        return {"start": self.start() if self.table else "", "names": self.names_page() if self.directory else "", "tools": self.tools_page() if self.page_ok("tools") else "",
                "watch": self.watch_page() if self.rules else ""}

    # ---------- marks that profile.js sorts by ----------

    def tags(self, url, text=""):
        """Which types of organisation a report speaks of (own), whom its groups go after (via), and which kind of product a flaw is in (use)."""
        own, via = self.speaks.get(url, ((), ()))
        use = self.kind_of.get(self.needs.product(text), "") if text else ""
        return "".join(f' data-{k}="{" ".join(sorted(v))}"' for k, v in (("own", own), ("via", via), ("use", [use] if use else [])) if v)

    def title(self, title, url):
        """A report's title, or whom it is about."""
        groups = self.about.get(url)
        return title or (self.t("report-on", names=", ".join(map(self.name, groups))) if groups else _host(url))

    def for_you(self, key):
        """A line that appears once the reader has chosen an organisation."""
        return f'<p class="note mine" {self.badges()} hidden>{self.t(key)} <a href="{self.link("start")}">{self.t("change")}</a></p>\n' if self.table else ""

    def badges(self):
        return f'data-own-words="{self.t("why-own")}" data-via-words="{self.t("why-via")}" data-use-words="{self.t("why-use")}"'

    # ---------- the guide ----------

    def start(self):
        names = {g["group"]: _(self.name(g["group"])) for g in self.table}
        box = lambda group, key, text: f'<label><input type="checkbox" name="{group}" value="{key}"> {_(text)}</label>'
        orgs = "".join(box("org", k, self.say(v)) for k, v in self.land.sectors.items() if k != "any")
        uses = "".join(box("use", key, self.say(name)) for key, name in self.needs.keys.items())
        steps = "".join(f'<li><a href="#s{k}" data-step="{k}"><b>{k}</b> {self.t(f"step-{k}")}</a></li>' for k in (1, 2, 3, 4))
        turn = lambda k: '<p class="turn">' + (f'<a href="#s{k - 1}" data-step="{k - 1}">{self.t("back")}</a>' if k > 1 else "") + (f'<a class="go" href="#s{k + 1}" data-step="{k + 1}">{self.t("next")}: {self.t(f"step-{k + 1}")}</a>' if k < 4 else "") + "</p>"
        groups = ""
        for g in sorted(self.table, key=lambda g: (g["most_active"], g["last"]), reverse=True):
            groups += f'''<article class="card" data-name="{names[g['group']]}" data-via="{' '.join(g['hits'])}" data-ways="{' '.join(g['ways'])}">
<h3>{"★ " if g["most_active"] else ""}{names[g["group"]]}</h3><p>{_(self.say(g["path"])) or self.t('not-described-yet')}</p>
<p class="s">{self.t('last-report')}: <a href="{_url(g['last_url'])}">{self.day(g['last'])}</a></p></article>
'''
        body = self.top(self.t("start-title"), self.t("start-intro"))
        body += f'''<div class="w guide" id="guide" {self.badges()} data-nobody-words="{self.t("nobody-chosen")}">
<ol class="steps">{steps}</ol>
<section id="s1" class="step"><h2>{self.t("ask-org")}</h2><p class="text">{self.t("ask-org-note")}</p><div class="boxes">{orgs}</div>
<h2>{self.t("ask-use")}</h2><p class="text">{self.t("ask-use-note")}</p><div class="boxes">{uses}</div>
<p class="note">{self.t("stays-here")}</p>{turn(1)}</section>
<section id="s2" class="step"><h2>{self.t("step-2")}</h2><p class="text sum" id="sum2" data-named="{self.t("sum-named")}" data-none="{self.t("sum-none")}" data-any="{self.t("sum-any")}"></p>
<div class="cards" data-rank="groups">
{groups}</div><p class="text">{self.t("groups-more")} <a href="{self.link("groups")}">{self.t("threat-landscape")}</a></p>{turn(2)}</section>
<section id="s3" class="step"><h2>{self.t("step-3")}</h2>{self._ways() if self.page_ok("watch") else f'<p class="text">{self.t("watch-later")}</p>'}{self._tools_seen() if self.page_ok("tools") else ""}{self._flaws()}{turn(3)}</section>
<section id="s4" class="step"><h2>{self.t("step-4")}</h2><p class="text">{self.t("reports-note")}</p>{self._reports()}
<p class="text"><button type="button" class="link" id="copy" data-done="{self.t("copied")}" hidden>{self.t("copy-link")}</button></p>{turn(4)}</section>
</div>
'''
        return self.shell("start", self.t("start-title"), body)

    def _techniques(self, numbers):
        """Links to ATT&CK's pages on how to find each technique."""
        links = [f'<a href="https://attack.mitre.org/detectionstrategies/{self.base.techniques.hunt[t]}/">{_(self.base.techniques.names[t])}</a> <span class="s in">{t}</span>' for t in numbers if t in self.base.techniques.hunt]
        return "; ".join(links)

    def _ways(self):
        out = f'<p class="text">{self.t("ways-note")}</p>'
        for stage in ("in", "after"):
            cards = ""
            for w in (w for w in self.base.ways if w["stage"] == stage):
                who = [g for g in self.table if w["key"] in g["ways"]]
                rules = sum(bool(set(ttps) & set(w["ttps"])) for _r, _t, ttps in self.rules)
                cards += f'''<article class="card way" data-way="{w['key']}"{f' data-use="{w["use"]}"' if w.get("use") else ""}>
<h3>{_(w["name"][self.lang])}</h3><p class="s who" data-form="{self.t("done-by")}">{self.t("done-by").replace("{names}", ", ".join(_(self.name(g["group"])) for g in who)) if who else self.t("done-by-nobody")}</p>
<p><b>{self.t("signs")}</b> {_(w["signs"][self.lang])}</p><p><b>{self.t("check")}</b> {_(w["check"][self.lang])}</p>
{f'<p class="s"><b>{self.t("hunt")}</b> {self._techniques(w["ttps"])}</p>' if w["ttps"] else ""}{f'<p class="s"><a href="{self.link("watch")}?way={w["key"]}">{self.t("rules-for-way")}: {rules}</a></p>' if rules else ""}</article>
'''
            out += f'<h3 class="part">{self.t("stage-" + stage)}</h3><div class="cards" data-rank="ways">\n{cards}</div>\n'
        return out

    def _tools_seen(self):
        rows = ""
        for t in sorted((t for t in self.base.tools if t["name"] in self.users), key=lambda t: -len(self.users[t["name"]])):
            who = self.users[t["name"]]
            rules = len(self.base.by_tool[t["name"]]) if self.rules else 0
            more = f' <a href="{self.link("watch")}?find={_(t["name"])}">{self.t("rules-for-way")}: {rules}</a>' if rules else ""
            rows += f'<li data-groups="{_("|".join(self.name(g) for g in who))}"><b>{_(t["name"])}</b>: {_(t["what"][self.lang])} <span class="s in who" data-form="{self.t("done-by")}">{self.t("done-by").replace("{names}", ", ".join(_(self.name(g)) for g in who))}</span>{more}</li>\n'
        return f'<h3 class="part">{self.t("tools-seen")}</h3><p class="text">{self.t("tools-seen-note")} <a href="{self.link("tools")}">{self.t("base-tools")}</a></p><ul class="lines" id="toolset">{rows}</ul>\n' if rows else ""

    def _flaws(self):
        """Exploited flaws from the newest approved brief, sorted by the products the reader runs."""
        if not self.briefs:
            return ""
        sections = self.briefs[max(self.briefs)][self.lang][1]
        lines = [(t, u) for heading, _i, parts in sections if heading.startswith(FLAWS) for _q, items in parts for t, u in items if u]
        rows = "".join(f'<li{self.tags(u, t)}><a href="{_url(u)}">{_(t)}</a></li>' for t, u in dict(lines).items())
        return f'<h3 class="part">{self.t("flaws")}</h3><p class="text">{self.t("flaws-note")} <a href="{self.link(self.newest())}">{self.t("weekly-brief")}</a></p><ul class="lines" data-rank data-most="12">{rows}</ul>\n' if rows else ""

    def _reports(self):
        since = (self.now - timedelta(days=365)).date().isoformat()        # an old report that names your field shouldn't stand above this week's
        rows = "".join(f'<li{self.tags(u)}>{self.day(d)} <a href="{_url(u)}">{_(self.title(t, u))}</a> <span class="s in">{_(self.by(s))}</span></li>\n' for d, s, t, u, _g in self.covered if d >= since)
        brief = f'<p><a class="go" href="{self.link(self.newest())}">{self.t("read-the-brief")}</a></p>' if self.briefs else ""
        return f'{brief}<ul class="lines" data-rank data-most="{MOST // 2}">{rows}</ul><p class="text"><a href="{self.link("archive")}">{self.t("archive")}</a></p>'

    # ---------- the knowledge base ----------

    def names_page(self):
        rows = ""
        here = {g["group"] for g in self.table}
        for g in sorted(self.directory, key=lambda g: (not g["own"], g["name"].casefold())):
            link = f'<a href="{self.link("groups")}?find={_(self.name(g["name"]))}">{self.t("names-here")}</a>' if g["name"] in here else ""
            rows += f'<tr data-family="{"own" if g["own"] else "all"}"><th scope="row"><b>{_(self.name(g["name"]))}</b></th><td data-l="{self.t("names-also")}">{_(", ".join(g["also"]))}</td><td data-l="{self.t("names-country")}">{_(g["country"])}</td><td>{link}</td></tr>\n'
        head = "".join(f'<th scope="col" style="width:{w}">{t}</th>' for w, t in (("22%", self.t("group")), ("54%", self.t("names-also")), ("10%", self.t("names-country")), ("14%", "")))
        body = self.top(self.t("names-title"), self.t("names-intro"))
        body += f'''<section class="w"><p class="text">{self.t("names-note")}</p>
{self._search(self.t("names-find"), self.example("names"), self.t("n-of-all"))}<table class="t" id="list"><thead><tr>{head}</tr></thead><tbody>
{rows}</tbody></table><p id="none" hidden>{self.t("nothing-here-matches")}</p></section>
'''
        return self.shell("names", self.t("names-title"), body)

    def tools_page(self):
        rows = ""
        for key, kind in self.base.kinds.items():
            for t in (t for t in self.base.tools if t["kind"] == key):
                who = self.users.get(t["name"], {})
                seen = ", ".join(f'<a href="{_url(u)}">{_(self.name(g))}</a>' for g, u in sorted(who.items())) or f'<span class="s in">{self.t("not-seen-here")}</span>'
                rules = len(self.base.by_tool[t["name"]]) if self.rules else 0
                find = ([f'<a href="{self.link("watch")}?find={_(t["name"])}">Sigma: {rules}</a>'] if rules else []) + [f'<a href="{_url(h["url"])}">{_(h["by"])}</a>' + (f' ({_(h["note"][self.lang])})' if h.get("note") else "") for h in t["hunts"]]
                rows += f'''<tr data-family="{key}"><th scope="row"><b>{_(t["name"])}</b><span class="s">{_(", ".join(t["also"]))}</span></th><td data-l="{self.t("tool-what")}">{_(t["what"][self.lang])} <a href="{_url(t["url"])}">{_(self.t("the-source") if t["by"].startswith("the ") else t["by"])}</a></td>
<td data-l="{self.t("tool-who")}">{seen}</td><td data-l="{self.t("tool-find")}">{"<br>".join(find) or self.t("no-rules")}</td></tr>
'''
        option = "".join(f'<option value="{k}">{_(v[self.lang])}</option>' for k, v in self.base.kinds.items())
        head = "".join(f'<th scope="col" style="width:{w}">{t}</th>' for w, t in (("20%", self.t("tool")), ("38%", self.t("tool-what")), ("22%", self.t("tool-who")), ("20%", self.t("tool-find"))))
        body = self.top(self.t("tools-title"), self.t("tools-intro"))
        body += f'''<section class="w">{self.made()}<div class="tools"><label for="by">{self.t("tool-kind")}<select id="by"><option value="all">{self.t("all-kinds")}</option>{option}</select></label>
<label for="find">{self.t("tool-find-one")}<input id="find" type="search" placeholder="{self.example("groups")}"></label><span class="count" id="count" aria-live="polite" data-form="{self.t("n-of-all")}"></span></div>
<table class="t" id="list"><thead><tr>{head}</tr></thead><tbody>
{rows}</tbody></table><p id="none" hidden>{self.t("nothing-here-matches")}</p></section>
'''
        return self.shell("tools", self.t("tools-title"), body)

    def watch_page(self):
        rows, ways = "", {w["key"]: w for w in self.base.ways}
        for r, tools, ttps in self.rules:
            on = [k for k, w in ways.items() if set(ttps) & set(w["ttps"])]
            finds = ", ".join([_(t) for t in tools] + [f'{_(self.base.techniques.names[t])} <span class="s in">{t}</span>' for t in ttps])
            rows += f'<tr data-family="{" ".join(on)}" data-tool="{_("|".join(tools))}" data-url="{_url(r["url"])}" data-author="{_(r["author"])}" data-title="{_(r["title"])}" data-level="{r["level"]}"><th scope="row"><a href="{_url(r["url"])}" lang="en">{_(r["title"])}</a><span class="s">{_(r["author"])}</span></th><td data-l="{self.t("rule-finds")}">{finds}</td><td data-l="{self.t("rule-log")}">{_(r["log"])}</td><td data-l="{self.t("rule-level")}">{self.t("level-" + r["level"])}</td></tr>\n'
        option = "".join(f'<option value="{k}">{_(w["name"][self.lang])}</option>' for k, w in ways.items() if w["ttps"])
        head = "".join(f'<th scope="col" style="width:{w}">{t}</th>' for w, t in (("40%", self.t("rule")), ("32%", self.t("rule-finds")), ("17%", self.t("rule-log")), ("11%", self.t("rule-level"))))
        body = self.top(self.t("watch-title"), self.t("watch-intro"))
        body += f'''<section class="w"><p class="text">{self.t("watch-note")}</p><div class="tools"><label for="by">{self.t("rule-way")}<select id="by"><option value="all">{self.t("all-ways")}</option>{option}</select></label>
<label for="find">{self.t("rule-find")}<input id="find" type="search" placeholder="{self.example("watch")}"></label><span class="count" id="count" aria-live="polite" data-form="{self.t("n-of-all")}"></span>
<button type="button" class="link" id="grab">{self.t("rule-grab")}</button></div>
<table class="t" id="list"><thead><tr>{head}</tr></thead><tbody>
{rows}</tbody></table><p id="none" hidden>{self.t("nothing-here-matches")}</p></section>
'''
        return self.shell("watch", self.t("watch-title"), body)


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
