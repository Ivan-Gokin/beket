"""The pages that start from the reader: who you are, who attacks you, what to watch for, which reports to read first. And the knowledge base.

Everything stands in the page as plain text. site/profile.js sorts it for the organisation the reader chose, in the reader's browser; nothing is sent anywhere."""
import html
import json
import re
from datetime import timedelta
from urllib.parse import urlsplit

from . import readings, topics, ttps
from .bulletin import LINK, flaws
from .girs import FLAWS
from .landscape import _fold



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
        self.attack, self.heat = ttps.Attack(folder), []
        if self.page_ok("watch"):       # the stored history, with what is known today
            self.heat = [r for r in ttps.merged(ttps.saved(self.store), ttps.evidence(self.rows, self.attack), {r["url"] for r in self.rows if r.get("ttps")}) if r["group"] in shown and r["technique"] in self.attack.techniques]
        self.heated = {r["group"] for r in self.heat}
        self.campaigns = [c for c in self.land.campaigns(self.mine) if c["group"] in shown and c["seen"] >= (self.now - timedelta(days=365)).date().isoformat()]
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
        there = {"techniques": self.heat, "names": self.directory, "tools": self.page_ok("tools"), "watch": self.rules, "links": self.links, "reports": self.reports}
        return [page for page, content in there.items() if content]

    def guide_pages(self):
        return {"start": self.start() if self.table else "", "campaigns": self.campaign_page() if self.campaigns else "", "techniques": self.techniques_page() if self.heat else "", "names": self.names_page() if self.directory else "", "tools": self.tools_page() if self.page_ok("tools") else "",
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
        return self.say(title) or (self.t("report-on", names=", ".join(map(self.name, groups))) if groups else _host(url))

    def for_you(self, key):
        """A line that appears once the reader has chosen an organisation."""
        return f'<p class="note mine" {self.badges()} hidden>{self.t(key)} <a href="{self.link("start")}">{self.t("change")}</a></p>\n' if self.table else ""

    def more(self):
        return f'<p><button type="button" class="link more" data-form="{self.t("more")}" hidden></button></p>'

    def badges(self):
        return f'data-own-words="{self.t("why-own")}" data-via-words="{self.t("why-via")}" data-use-words="{self.t("why-use")}"'

    # ---------- the guide ----------

    def start(self):
        box = lambda group, key, text: f'<label><input type="checkbox" name="{group}" value="{key}"> {_(text)}</label>'
        orgs = "".join(box("org", k, self.say(v)) for k, v in self.land.sectors.items() if k != "any")
        uses = "".join(box("use", key, self.say(name)) for key, name in self.needs.keys.items())
        steps = "".join(f'<li><a href="#s{k}" data-step="{k}"><b>{k}</b> {self.t(f"step-{k}")}</a></li>' for k in (1, 2, 3, 4))
        turn = lambda k: '<p class="turn">' + (f'<a href="#s{k - 1}" data-step="{k - 1}">{self.t("back")}</a>' if k > 1 else "") + (f'<a class="go" href="#s{k + 1}" data-step="{k + 1}">{self.t("next")}: {self.t(f"step-{k + 1}")}</a>' if k < 4 else "") + "</p>"
        body = self.top(self.t("start-title"), self.t("start-intro"))
        body += f'''<div class="w guide" id="guide" {self.badges()} data-nobody-words="{self.t("nobody-chosen")}" data-quiet-days="365">
<ol class="steps">{steps}</ol>
<section id="s1" class="step"><h2>{self.t("ask-org")}</h2><p class="text">{self.t("ask-org-note")}</p><div class="boxes">{orgs}</div>
<details class="fold"><summary>{self.t("ask-use")}</summary><p class="text">{self.t("ask-use-note")}</p><div class="boxes">{uses}</div></details>
<p class="s">{self.t("stays-here")}</p>{turn(1)}</section>
<section id="s2" class="step"><h2>{self.t("step-2")}</h2><p class="text sum" id="sum2" data-named="{self.t("sum-named")}" data-none="{self.t("sum-none")}" data-any="{self.t("sum-any")}" data-hidden="{self.t("sum-hidden")}"></p>
<table class="t"><thead><tr>{self.group_head()}</tr></thead><tbody data-rank="groups" data-most="6">
{self.group_rows()}</tbody></table>{self.more()}{f'<p class="s">{self.starred()}</p>' if self.starred() else ""}{self.mark_legend(self.table)}{self.known()}{turn(2)}</section>
<section id="s3" class="step"><h2>{self.t("step-3")}</h2>{self.plan() if self.page_ok("plan") else ""}{self._techniques_part()}{f'<details class="fold"{"" if self.heat or self.page_ok("plan") else " open"}><summary>{self.t("ways-plain")}</summary>{self._ways()}</details>' if self.page_ok("watch") else f'<p class="text">{self.t("watch-later")}</p>'}{self._tools_seen() if self.page_ok("tools") else ""}{self._flaws()}{turn(3)}</section>
<section id="s4" class="step"><h2>{self.t("step-4")}</h2><p class="text">{self.t("reports-note")}</p>{self._reports()}
<p class="text"><button type="button" class="link" id="copy" data-done="{self.t("copied")}" hidden>{self.t("copy-link")}</button></p>{turn(4)}</section>
</div>
'''
        return self.shell("start", self.t("start-title"), body)

    def plan(self):
        """The basics, which are the same for everyone, and a place for the steps that profile.js picks for the reader."""
        cards = {True: "", False: ""}
        for m in self.base.measures:
            basis = [f'<a href="https://attack.mitre.org/mitigations/{a}/">ATT&amp;CK {a}</a>' for a in m["attack"]] + [f'<a href="{_url(x["url"])}">{_(x["by"])}</a>' for x in m.get("more") or []]
            cards[bool(m.get("basic"))] += f'''<li class="card" data-ways="{" ".join(m["ways"])}" data-use="{" ".join(m.get("use") or [])}" data-counts="{"yes" if m.get("counts", True) else "no"}"><h3>{_(m["name"][self.lang])}</h3><p class="s"><span class="tag">{self.t("cost-" + m["cost"])}</span> <span class="touch"></span></p>
<p class="how-to">{_(m["how"][self.lang])}</p><p class="see"><b>{self.t("plan-check")}</b> {_(m["check"][self.lang])}</p>{f'<p class="s">{self.t("plan-basis")}: {", ".join(basis)}</p>' if basis else ""}</li>
'''
        names = {"ways": {w["key"]: w["name"][self.lang] for w in self.base.ways}, "use": {k: self.say(v) for k, v in self.needs.keys.items()}}
        return f'''<h3 class="part">{self.t("plan-title")}</h3><p class="text">{self.t("plan-intro")}</p>
<ol class="cards plan" id="plan" data-touches="{self.t("plan-touches")}">
{cards[True]}</ol>
<div id="plan-you" data-field="{self.t("plan-by-field")}" data-run="{self.t("plan-by-use")}" data-names="{_(json.dumps(names, ensure_ascii=False))}" hidden><h3 class="part">{self.t("plan-you")}</h3><p class="text" id="plan-none">{self.t("plan-you-none")}</p><ol class="cards plan"></ol></div>
<p><button type="button" class="link" id="plan-copy" data-done="{self.t("copied")}" hidden>{self.t("plan-copy")}</button></p>
<p class="note">{self.t("plan-limits")}</p>
<details class="fold"><summary>{self.t("plan-rest")}</summary><ol class="cards plan" id="plan-rest">
{cards[False]}</ol></details>
'''

    def _techniques_part(self):
        if not self.heat:
            return ""
        if not self.page_ok("plan"):
            return self.heatmap() + self.known()
        return f'<details class="fold"><summary>{self.t("heat-fold")}</summary>{self.heatmap()}</details>{self.known()}'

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
<h3>{_(w["name"][self.lang])}</h3><p class="s who" data-form="{self.t("done-by")}">{self.t("done-by").replace("{names}", _few([self.name(g["group"]) for g in who])) if who else self.t("done-by-nobody")}</p>
<p>{_(w["signs"][self.lang])}</p><details><summary>{self.t("check")}</summary><p>{_(w["check"][self.lang])}</p>
{f'<p class="s"><b>{self.t("hunt")}</b> {self._techniques(w["ttps"])}</p>' if w["ttps"] else ""}{f'<p class="s"><a href="{self.link("watch")}?way={w["key"]}">{self.t("rules-for-way")}: {rules}</a></p>' if rules else ""}</details></article>
'''
            out += f'<h3 class="part">{self.t("stage-" + stage)}</h3><div class="cards" data-rank="ways" data-most="{6 if stage == "in" else 3}">\n{cards}</div>{self.more()}\n'
        return out

    def _tools_seen(self):
        rows = ""
        for t in sorted((t for t in self.base.tools if t["name"] in self.users), key=lambda t: -len(self.users[t["name"]])):
            who = self.users[t["name"]]
            rules = len(self.base.by_tool[t["name"]]) if self.rules else 0
            more = f' <a href="{self.link("watch")}?find={_(t["name"])}">{self.t("rules-for-way")}: {rules}</a>' if rules else ""
            rows += f'<li data-groups="{_("|".join(self.name(g) for g in who))}"><b>{_(t["name"])}</b>: {_(t["what"][self.lang])} <span class="s in who" data-form="{self.t("done-by")}">{self.t("done-by").replace("{names}", _few([self.name(g) for g in who]))}</span>{more}</li>\n'
        return f'<details class="fold"><summary>{self.t("tools-seen")}</summary><p class="text">{self.t("tools-seen-note")} <a href="{self.link("tools")}">{self.t("base-tools")}</a></p><ul class="lines" id="toolset">{rows}</ul></details>\n' if rows else ""

    def _flaws(self):
        """Exploited flaws from the newest approved brief, sorted by the products the reader runs."""
        if not self.issues:
            return ""
        newest = self.issues[-1]
        if newest in self.bulletins:
            lines = [(re.sub(r"\*\*|\[[A-F][1-6]\]", "", LINK.sub(r"\1", f"{name}: {what}")).strip(), (LINK.search(name) or [None, None, self.link(self.newest())])[2]) for name, what, *_flaw in flaws(self.bulletins[newest][self.lang])]
        else:
            sections = self.briefs[newest][self.lang][1]
            lines = [(t, u) for heading, _i, parts in sections if heading.startswith(FLAWS) for _q, items in parts for t, u in items if u]
        rows = "".join(f'<li{self.tags(u, t)}><a href="{_url(u)}">{_(t)}</a></li>' for t, u in dict(lines).items())
        return f'<details class="fold"><summary>{self.t("flaws")}</summary><p class="text">{self.t("flaws-note")} <a href="{self.link(self.newest())}">{self.t("weekly-brief")}</a></p><ul class="lines" data-rank data-most="10">{rows}</ul>{self.more()}</details>\n' if rows else ""

    def _reports(self):
        since = (self.now - timedelta(days=365)).date().isoformat()        # an old report that names your field shouldn't stand above this week's
        out = f'<p><a class="go" href="{self.link(self.newest())}">{self.t("read-the-brief")}</a></p>' if self.issues else ""
        for need in self.needs.girs:
            rows = "".join(f'<li{self.tags(u, t)}>{self.day(d)} <a href="{_url(u)}">{_(self.title(t, u))}</a> <span class="s in">{_(self.by(s))}</span></li>\n' for d, s, t, u, gir in self.covered if gir == need["id"] and d >= since and (gir != FLAWS or not self.needs.watched or self.needs.product(t)))
            if rows:
                out += f'<h3 class="part">{need["id"]}: {_(self.say(need["name"]))}</h3><p class="text">{_(self.say(need["question"]))}</p><ul class="lines" data-rank data-most="5" data-mine data-only>{rows}</ul>'
        return out + f'<p class="text"><a href="{self.link("archive")}">{self.t("archive")}</a></p>'

    # ---------- the heat map ----------

    def known(self):
        """What such a list can and can't tell."""
        return f'<details class="note known"><summary>{self.t("known")}</summary>{"".join(f"<p>{self.t(k)}</p>" for k in ("known-gaps", "known-others", "known-nobody", "known-use"))}</details>'

    def heatmap(self):
        """Tactics are the rows, because fifteen columns fit no screen. heat.js counts the cells again for the groups chosen."""
        names, rows = sorted({self.name(r["group"]) for r in self.heat}, key=str.casefold), ""
        at = {n: k for k, n in enumerate(names)}
        by = {}
        for r in self.heat:
            by.setdefault(r["technique"], set()).add(r["group"])
        for tactic, name in self.attack.tactics.items():
            mine = sorted((t for t in by if self.attack.tactic(t) == tactic), key=lambda t: (-len(by[t]), t))
            cells = "".join(f'<button type="button" class="cell" data-t="{t}" data-name="{_(self.attack.name(t))}" data-hunt="{self.base.techniques.hunt.get(t, "")}" data-level="{min(4, len(by[t]))}" aria-expanded="false"><span>{_(self.attack.name(t))}</span> <i>{len(by[t])}</i></button>' for t in mine)
            rows += f'<div class="row"><b>{_(name[self.lang])}</b><div class="cells">{cells}</div></div>\n' if cells else ""
        proof = {"version": self.attack.version, "groups": names, "rows": [[at[self.name(r["group"])], r["technique"], r["seen"], r["url"], self.say(r["title"]) or self.by(r["source"]), r["words"], *({readings.READ: ["read"], readings.EXTRACT: ["extract"], readings.ABLE: ["can"], readings.EXTRACT_ABLE: ["can"]}.get(r["how"]) or ())] for r in self.heat]}
        option = "".join(f'<option value="{k}">{_(n)}</option>' for k, n in enumerate(names))
        return f'''<p class="text">{self.t("heat-note")}</p><div class="tools heat-tools"><label for="who">{self.t("heat-whose")}<select id="who"><option value="all">{self.t("heat-all")}</option>{option}</select></label><button type="button" class="link" id="layer">{self.t("heat-layer")}</button></div>
<p class="s" id="heat-form">{self.t("heat-many")}</p>
<div id="heat" data-one="{self.t("heat-one")}" data-many="{self.t("heat-many")}" data-about="{re.sub("<[^>]+>", "", self.t("known"))}">
{rows}</div><div id="proof" class="note" data-stated="{self.t("heat-stated")}" data-read="{self.t("heat-read")}" data-extract="{self.t("heat-extract")}" data-can="{self.t("heat-can")}" data-hunt="{self.t("heat-hunt")}" hidden></div><p id="heat-empty" class="text" hidden>{self.t("heat-empty")}</p>
<script type="application/json" id="evidence">{json.dumps(proof, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")}</script>
'''

    def techniques_page(self):
        up = "../" if self.lang == "en" else ""
        body = self.top(self.t("techniques-title"), self.t("techniques-intro")) + f'<section class="w">{self.heatmap()}{self.known()}<p class="s"><a href="{up}data/techniques.csv">{self.t("heat-csv")}</a></p></section>\n'
        return self.shell("techniques", self.t("techniques-title"), body)

    # ---------- campaigns ----------

    def campaign_page(self):
        """One card a campaign. It is put together from the reports, so nobody has to keep it up to date."""
        here, ways, cards = {g["group"]: g for g in self.table}, {w["key"]: w for w in self.base.ways}, ""
        month = (self.now - timedelta(days=30)).date().isoformat()
        for c in self.campaigns:
            g, newest = here[c["group"]], c["reports"][0]
            what = next((self.say(r["new"]) for r in c["reports"] if r.get("new")), "") or next((self.say(r["title"]) for r in c["reports"] if r["title"]), "") or self.say(g["path"])
            when = self.day(c["seen"]) if c["start"] == c["seen"] else f"{self.day(c['start'])} - {self.day(c['seen'])}"
            whom = ", ".join(self.say(self.land.sectors[h]) for h in g["hits"][:3]) + (f" +{len(g['hits']) - 3}" if len(g["hits"]) > 3 else "")
            how = ", ".join(ways[w]["name"][self.lang] for w in g["ways"] if ways[w]["stage"] == "in")
            tools = [t for t in c["tools"] if t.split(".")[0] == t or t.split(".")[0] not in c["tools"]]
            linked = lambda t: f'<a href="{self.link("watch")}?find={_(t)}">{_(t)}</a>' if self.rules and self.base.by_tool.get(t) else _(t)
            own = sorted({s for r in c["reports"] for s in r.get("sectors") or []})
            sources = "".join(f'<li>{self.day(r["date"])} <a href="{_url(r["url"])}">{_(self.say(r["title"]) or self.by(self.source(r)))}</a></li>' for r in c["reports"])
            cards += f'''<li class="card"{f' data-own="{" ".join(own)}"' if own else ""} data-via="{" ".join(g["hits"])}"><h3>{_(self.name(c["group"]))}</h3>
<p class="s">{when}{f' <span class="tag on" data-day="{c["seen"]}" data-days="30">{self.t("campaign-now")}</span>' if c["seen"] >= month else ""}</p><p>{_(_cap(what))}</p>
<details><summary>{self.t("details")}</summary><p class="s"><b>{self.t("goes-after")}:</b> {_(whom) or self.t("not-known")}</p>{f'<p class="s"><b>{self.t("how-it-gets-in")}:</b> {_(how)}</p>' if how else ""}{f'<p class="s"><b>{self.t("base-tools")}:</b> {", ".join(map(linked, tools))}</p>' if tools else ""}{f'<p class="s"><b>{self.t("campaign-links")}:</b> {self.relatives(c["group"])}</p>' if c["group"] in self.kin else ""}
<ul class="s">{sources}</ul><p class="s"><a href="{self.link("groups")}?find={_(self.name(c["group"]))}">{self.t("names-here")}</a></p></details></li>
'''
        body = self.top(self.t("campaigns-title"), self.t("campaigns-intro")) + f'''<section class="w">{self.for_you("for-you-campaigns")}<ul class="cards" data-rank data-most="12">
{cards}</ul>{self.more()}<p class="s text">{self.t("campaigns-note")}</p>{self.mark_legend([here[c["group"]] for c in self.campaigns])}{self.known()}</section>
'''
        return self.shell("campaigns", self.t("campaigns-title"), body)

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


def _few(names, most=3):
    return _(", ".join(names[:most]) + (f" +{len(names) - most}" if len(names) > most else ""))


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
