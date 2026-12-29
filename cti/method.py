"""The pages that show how the programme is built: the pipeline step by step, requirements, products, sources and scales. Made from the same files that the program works by, so they can't drift apart."""
import csv
import io
import math
import re
import zipfile
from urllib.parse import urlsplit

from . import language, sources
from .content import ENGINE, read
from .guide import _, _host, _url
from .landscape import _cell

PAGES = ("pipeline", "requirements", "products", "collection", "sources", "scales")
OTHERS = ("brief", "feedback")        # the newest bulletin, and the form for readers
WHO = ("rules", "ai", "person")
MARKS = {"sources", "girs", "types", "all_types"}
GROUPS = ("team", "vendor", "social", "news", "data")


def load(folder):
    """method.yaml, or nothing: a copy can do without these pages."""
    if not (folder / "method.yaml").is_file():
        return {}
    data = read("method.yaml", folder)
    pair = lambda v, kind: isinstance(v, dict) and set(v) == set(language.LANGUAGES) and all(isinstance(x, kind) and x for x in v.values())
    two = lambda v: pair(v, list) and all(len(x) == 2 for x in v.values())
    for page in PAGES:
        p = data.get(page)
        if not isinstance(p, dict) or not pair(p.get("title"), str) or not pair(p.get("intro"), str) or not all(map(two, p.get("how") or [None])):
            raise SystemExit(f"method.yaml: {page} needs title, intro and how, each in {' and '.join(language.LANGUAGES)}; a step in how is a rule and why")
    cycle = data.get("cycle") or {}
    phases = [p.get("key") for p in cycle.get("phases") or []]
    if not phases or not pair(cycle.get("title"), str) or not two(cycle.get("middle")) or not all(set(p) == {"key", "name", "what", "pages"} and pair(p["name"], str) and pair(p["what"], str) for p in cycle["phases"]):
        raise SystemExit("method.yaml: cycle needs title, middle (two short lines) and phases, each with key, name, what and pages")
    more = cycle.get("reference")
    if more and (more.get("from") not in phases or not pair(more.get("title"), str) or not pair(more.get("what"), str)):
        raise SystemExit("method.yaml: reference of the cycle needs from (a phase), title and what")
    flow = data["pipeline"]
    if flow.get("feedback") and (not pair(flow["feedback"], str) or not all(u.startswith("https://") for u in flow["feedback"].values())):
        raise SystemExit("method.yaml: feedback of the pipeline needs an https address in each language")
    for s in flow.get("steps") or [{}]:
        if not isinstance(s, dict) or set(s) != {"name", "phase", "by", "what", "without", "see"} or s["phase"] not in phases or not all(pair(s[k], str) for k in ("name", "what", "without")) or not s["by"] or set(s["by"]) - set(WHO) \
                or not all(x in (*PAGES, *OTHERS) or (ENGINE / x).is_file() or (folder.parent / x).is_file() for x in s["see"]) or any(set(re.findall(r"{(\w+)}", t)) - MARKS for t in s["what"].values()):
            raise SystemExit(f"method.yaml: a step of the pipeline needs name, phase, by ({', '.join(WHO)}), what, without, and see with pages or files that exist: {s.get('name') if isinstance(s, dict) else s}")
    if not str(flow.get("repo", "https://")).startswith("https://"):
        raise SystemExit("method.yaml: repo must start with https://")
    c = data["collection"]
    many = lambda v, n: pair(v, list) and all(len(x) == n for x in v.values())
    if not c.get("ways") or not all(many(w, 4) for w in c["ways"]) or not all(map(two, c.get("stages") or [None])) \
            or not all(isinstance(w, dict) and set(w) == {"name", "what", "links"} and pair(w["what"], str) and all(str(u).startswith("https://") for u in w["links"].values()) for w in c.get("words") or [None]):
        raise SystemExit("method.yaml: collection needs ways (four cells each), words (name, what and links) and stages (a rule and why)")
    skills = data.get("skills")
    if skills and (not pair(skills.get("title"), str) or not pair(skills.get("intro"), str) or not all(
            isinstance(s, dict) and s.get("phase") in phases and s.get("name") and pair(s.get("what"), str) and (str(s.get("url", "")).startswith("https://") or (folder.parent / "skills" / str(s.get("folder")) / "SKILL.md").is_file() or (ENGINE / "skills" / str(s.get("folder")) / "SKILL.md").is_file()) for s in skills.get("list") or [{}])):
        raise SystemExit("method.yaml: skills needs title, intro and a list, each with phase, name, what, and url or a folder in skills/ with a SKILL.md")
    rest = data["products"].get("follow")
    if rest and (not pair(rest.get("title"), str) or not all(two({k: v for k, v in x.items() if k != "url"}) for x in rest.get("steps") or [{}])):
        raise SystemExit("method.yaml: follow needs title and steps, each a rule and why, and may have url")
    s = data["scales"]
    tlp = s.get("tlp") or {}
    if set(s.get("letters") or ()) != set("ABCDEF") or set(s.get("numbers") or ()) != set("123456") or not all(map(two, (*s["letters"].values(), *s["numbers"].values()))) \
            or not all(pair(v, str) for v in (tlp.get("labels") or {None: None}).values()) or tlp.get("ours") not in tlp["labels"] or not str(tlp.get("url")).startswith("https://"):
        raise SystemExit("method.yaml: scales needs letters A to F, numbers 1 to 6, and tlp with url, labels and ours")
    return data


def group(s):
    """What kind of source it is, for the page."""
    if s["kind"] not in ("rss", "page"):
        return "data"
    if s["section"] in ("social", "news"):
        return s["section"]
    return "team" if s["section"] == "alerts" and s["grade"] == "A" else "vendor"


def home(s):
    """The page a person opens, not the feed."""
    if s.get("home") or s["kind"] == "page" or not s.get("hosts"):
        return s.get("home") or s["url"]
    return s["url"].removesuffix(".rss") if s["section"] == "social" else f"https://{s['hosts'][0]}/"


def packed(name, adds, root):
    """A skill as a ZIP file: its folder, and files of the repo it refers to. The same files always give the same bytes."""
    root = root if (root / "skills" / name).is_dir() else ENGINE
    files = {p.relative_to(root / "skills").as_posix(): p for p in sorted((root / "skills" / name).rglob("*")) if p.is_file()} | {f"{name}/{to}": root / path for to, path in adds.items()}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for inside, path in files.items():
            z.writestr(zipfile.ZipInfo(inside, (1980, 1, 1, 0, 0, 0)), path.read_bytes(), zipfile.ZIP_DEFLATED)
    return buf.getvalue()


class Method:
    """The part of site.Site that builds these pages."""

    def prepare_method(self, folder):
        self.method = load(folder)
        self.sources = sorted(sources.load_config(folder)[0], key=lambda s: (GROUPS.index(group(s)), s["grade"], self.source_name(s).lower())) if self.method else []
        self.kinds = read("products.yaml", folder, list) if self.method and (folder / "products.yaml").is_file() else []

    @staticmethod
    def source_name(s):
        return s.get("name") or urlsplit(s["url"]).hostname.removeprefix("www.")

    def method_shelf(self):
        there = {"pipeline": True, "collection": True, "requirements": self.needs.girs, "products": self.kinds, "sources": self.sources, "scales": True}
        return [p for p in PAGES if self.method and there[p] and self.page_ok(p)]

    def method_pages(self):
        make = {"pipeline": self.pipeline_page, "collection": self.collection_page, "requirements": self.requirements_page, "products": self.products_page, "sources": self.sources_page, "scales": self.scales_page}
        return {p: make[p]() for p in self.method_shelf()}

    def _page(self, page, body, sheet=True):
        own = self.method[page]
        up = "../" if self.lang == "en" else ""
        steps = "".join(f"<li><b>{_(rule)}</b> {_(why)}</li>" for rule, why in (h[self.lang] for h in own["how"]))
        get = f'<p class="text"><a href="{up}data/{page}.csv">{self.t("method-csv")}</a></p>' if sheet else ""
        return self.shell(page, own["title"][self.lang], self.top(_(own["title"][self.lang]), _(own["intro"][self.lang])) + self.cycle(page) + body
                          + f'<section class="w"><h2>{self.t({"scales": "scale-how", "pipeline": "flow-how", "collection": "coll-how"}.get(page, "method-how"))}</h2><ol class="lines">{steps}</ol>{get}</section>\n')

    def _goes(self, page):
        """(address, name) of a page of the cycle, or None if it isn't on the site."""
        if page == "brief":
            return (self.link(self.newest()), self.t("weekly-brief")) if self.issues else None
        if page == "feedback":
            to = self.method["pipeline"].get("feedback")
            return (_url(to[self.lang]), self.t("feedback-link")) if to else None
        there = {"groups": bool(self.table), "techniques": bool(self.heat), **{p: True for p in self.method_shelf()}}
        return (self.link(page), self.t("threat-landscape" if page == "groups" else "base-" + page)) if there.get(page) else None

    def cycle(self, page):
        """The phases in a row, with this page's phase marked and the pages of each. On a wide screen the pipeline's own page shows them as a ring."""
        c, whole = self.method["cycle"], page == "pipeline"
        items = ""
        for k, p in enumerate(c["phases"], 1):
            links = [f'<a href="{to[0]}"{" aria-current=page" if x == page else ""}>{to[1]}</a>' for x in p["pages"] if (to := self._goes(x))]
            name = f'<b><i>{k}</i> {_(p["name"][self.lang])}</b>'
            anchor = "#" + p["key"] if whole else self.link("pipeline") + "#" + p["key"]
            name = f'<a class="ph" href="{anchor}">{name}</a>' if "pipeline" in self.method_shelf() else name
            items += f'<li{" class=now" if page in p["pages"] else ""}>{name}{"".join(links)}</li>'
        return f'<nav class="w cyc{" whole" if whole else ""}" aria-label="{_(c["title"][self.lang])}">{self._ring() if whole else ""}<ol class="cycle">{items}</ol></nav>\n'

    def _ring(self):
        c = self.method["cycle"]
        phases, (rx, ry, cx, cy, half, tall) = c["phases"], (310, 150, 430, 195, 104, 27)
        at = lambda deg: (cx + rx * math.cos(math.radians(deg)), cy + ry * math.sin(math.radians(deg)))
        step, spots, out = 360 / len(phases), [], ""
        for k in range(len(phases)):
            spots.append(at(-90 + step * k))
        inside = lambda x, y, spot: abs(x - spot[0]) < half + 7 and abs(y - spot[1]) < tall + 7
        for k in range(len(phases)):            # an arrow is the part of the ring that lies between two boxes
            path = [at(-90 + step * (k + n / 60)) for n in range(61)]
            path = [p for p in path if not inside(*p, spots[k]) and not inside(*p, spots[(k + 1) % len(phases)])]
            out += '<path class="arc" marker-end="url(#tip)" d="M' + "L".join(f"{x:.1f} {y:.1f}" for x, y in path) + '"/>'
        for k, (p, (x, y)) in enumerate(zip(phases, spots), 1):
            out += f'<a href="#{p["key"]}"{" class=lead" if k == 1 else ""}><rect x="{x - half:.1f}" y="{y - tall:.1f}" width="{2 * half}" height="{2 * tall}" rx="4"/><text x="{x:.1f}" y="{y + 6:.1f}">{k}. {_(p["name"][self.lang])}</text></a>'
        one, other = c["middle"][self.lang]
        return f'''<svg class="ring" viewBox="0 0 860 390" role="img" aria-label="{_(c["title"][self.lang])}"><defs><marker id="tip" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0 0L10 5L0 10z"/></marker></defs>{out}
<text class="mid" x="{cx}" y="{cy - 5}">{_(one)}</text><text class="mid" x="{cx}" y="{cy + 24}">{_(other)}</text></svg>'''

    @staticmethod
    def _table(head, rows):
        """head: [(width, title)], rows: [[cell]] where the first cell names the row. The titles stand by the cells on a phone."""
        top = "".join(f'<th scope="col" style="width:{w}">{t}</th>' for w, t in head)
        line = lambda r: f'<tr><th scope="row">{r[0]}</th>' + "".join(f'<td data-l="{t}">{c}</td>' for (_w, t), c in zip(head[1:], r[1:])) + "</tr>\n"
        return f'<table class="t"><thead><tr>{top}</tr></thead><tbody>\n{"".join(map(line, rows))}</tbody></table>'

    def answered(self, part):
        """Who answers a question: the program, the program in part, or a person, and why."""
        how, _sep, why = part["answer"].partition(": ")
        return self.t("answer-" + (how if how in ("no", "partly") else "rules")), self.say(why)

    def pipeline_page(self):
        flow, repo = self.method["pipeline"], self.method["pipeline"].get("repo", "").rstrip("/")
        n = {"sources": len(self.sources), "girs": len(self.needs.girs), "types": sum(bool(c.get("bulletin")) for c in self.kinds), "all_types": len(self.kinds)}
        steps = {}
        for s in flow["steps"]:
            who = "".join(f'<span class="tag by-{k}">{self.t("by-" + k)}</span>' for k in s["by"])
            see = [f'<a href="{self._goes(x)[0]}">{self._goes(x)[1]}</a>' if x in (*PAGES, *OTHERS) else f'<a href="{_url(repo)}/blob/main/{_(x)}"><code>{_(x)}</code></a>' for x in s["see"] if (self._goes(x) if x in (*PAGES, *OTHERS) else repo)]
            steps[s["phase"]] = steps.get(s["phase"], "") + f'''<li><h3>{_(s["name"][self.lang])}</h3><p class="who">{who}</p><p>{_(s["what"][self.lang].format(**n))}</p><p class="s">{_(s["without"][self.lang])}</p>{f'<p class="s">{self.t("flow-see")}: {", ".join(see)}</p>' if see else ""}</li>
'''
        more = self.method["cycle"].get("reference") or {}
        aside = f'<div class="aside"><h2>{_(more["title"][self.lang])}</h2><p>{_(more["what"][self.lang])}</p></div>\n' if more else ""
        parts = "".join(f'{aside if more and p["key"] == more["from"] else ""}<section id="{p["key"]}"><h2 class="phase">{_(p["name"][self.lang])}<span class="s">{_(p["what"][self.lang])}</span></h2><ol class="flow">\n{steps[p["key"]]}</ol></section>\n' for p in self.method["cycle"]["phases"] if p["key"] in steps)
        return self._page("pipeline", f'<div class="w flows">{parts}</div>\n{self._skills(repo)}', sheet=False)

    def _skills(self, repo):
        own = self.method.get("skills")
        if not own:
            return ""
        up, names, rows = "../" if self.lang == "en" else "", {p["key"]: p["name"][self.lang] for p in self.method["cycle"]["phases"]}, []
        for s in own["list"]:
            get = f'<a href="{_url(s["url"])}">{_(_host(s["url"]))}</a>' if s.get("url") else f'<a href="{up}data/{s["folder"]}.zip">{self.t("skill-zip")}</a>' + (f', <a href="{_url(repo)}/blob/main/skills/{s["folder"]}/SKILL.md">{self.t("skill-read")}</a>' if repo else "")
            rows.append((f'<code>{_(s["name"])}</code>', _(names[s["phase"]]), _(s["what"][self.lang]), f'{_(s["by"])}: {get}' if s.get("by") else get))
        return f'<section class="w" id="skills"><h2>{_(own["title"][self.lang])}</h2><p class="text">{_(own["intro"][self.lang])}</p>{self._table([(w, self.t(f"skill-{k}")) for k, w in (("name", "25%"), ("phase", "13%"), ("what", "38%"), ("get", "24%"))], rows)}</section>\n'

    def collection_page(self):
        c = self.method["collection"]
        ways = [[f"<b>{_(w[0])}</b>", *map(_, w[1:])] for w in (w[self.lang] for w in c["ways"])]
        words = [[f'<b>{_(w["name"])}</b>', _(w["what"][self.lang]) + '<span class="s">' + ", ".join(f'<a href="{_url(u)}">{_(n)}</a>' for n, u in w["links"].items()) + "</span>"] for w in c["words"]]
        stages = "".join(f"<li><h3>{_(name)}</h3><p>{_(why)}</p></li>" for name, why in (s[self.lang] for s in c["stages"]))
        body = f'''<section class="w"><h2>{self.t("coll-stages")}</h2><ol class="flow small">{stages}</ol></section>
<section class="w"><h2>{self.t("coll-ways")}</h2>{self._table([("20%", self.t("coll-way")), ("30%", self.t("coll-gives")), ("28%", self.t("coll-when")), ("22%", self.t("coll-here"))], ways)}</section>
<section class="w"><h2>{self.t("coll-words")}</h2>{self._table([("18%", self.t("coll-word")), ("82%", self.t("scale-means"))], words)}</section>
'''
        return self._page("collection", body, sheet=False)

    def requirements_page(self):
        body = ""
        for g in self.needs.girs:
            facts = "".join(f"<br><b>{self.t(key)}:</b> {_(self.say(g[field]))}" for key, field in (("req-decision", "decision"), ("req-test", "test")) if g.get(field))
            rows = []
            for p in g["parts"]:
                who, why = self.answered(p)
                rows.append([f'<span class="s">{_(p["id"])}</span>{_(self.say(p["question"]))}', who + (f'<span class="s">{_(why)}</span>' if why else "")])
            body += f'<section class="w"><h2>{_(g["id"])}. {_(self.say(g["name"]))}</h2><p class="text">{_(self.say(g["question"]))}{facts}</p>{self._table([("62%", self.t("req-question")), ("38%", self.t("req-answer"))], rows)}</section>\n'
        return self._page("requirements", body)

    def products_page(self):
        body = ""
        for inside in (True, False):
            rows = [[f'<b>{_(self.say(c["name"]))}</b>', _(", ".join(c["words"]))] for c in self.kinds if bool(c.get("bulletin")) == inside]
            if rows:
                key = "products-in" if inside else "products-out"
                body += f'<section class="w"><h2>{self.t(key)}</h2><p class="text">{self.t(key + "-note")}</p>{self._table([("26%", self.t("products-kind")), ("74%", self.t("products-names"))], rows)}</section>\n'
        if rest := self.method["products"].get("follow"):
            steps = "".join(f'<li><b>{_(rule)}</b> {_(why)}{f' <a href="{_url(s["url"])}">{_(_host(s["url"]))}</a>' if s.get("url") else ""}</li>' for s in rest["steps"] for rule, why in [s[self.lang]])
            body += f'<section class="w" id="follow"><h2>{_(rest["title"][self.lang])}</h2><ol class="lines">{steps}</ol></section>\n'
        return self._page("products", body)

    def sources_page(self):
        body = ""
        for k in GROUPS:
            rows = [[f'<a href="{_url(home(s))}">{_(self.source_name(s))}</a>', f'<span class="rate">{s["grade"]}</span>', self.day(s["checked"].isoformat()) if s.get("checked") else self.t("source-unchecked")] for s in self.sources if group(s) == k]
            if rows:
                body += f'<section class="w"><h2>{self.t("sources-" + k)}</h2><p class="text">{self.t(f"sources-{k}-note")}</p>{self._table([("60%", self.t("source")), ("18%", self.t("rating")), ("22%", self.t("source-checked"))], rows)}</section>\n'
        if "scales" in self.method_shelf():
            body = f'<div class="w"><p class="text"><a href="{self.link("scales")}">{self.t("scale-link")}</a></p></div>\n' + body
        return self._page("sources", body)

    def scales_page(self):
        s = self.method["scales"]
        rows = lambda marks: [[f'<span class="rate">{k}</span>', _(means), _(ours)] for k, (means, ours) in ((k, v[self.lang]) for k, v in sorted(marks.items()))]
        head = [("12%", self.t("rating")), ("30%", self.t("scale-means")), ("58%", self.t("scale-ours"))]
        tlp = s["tlp"]
        labels = [[f'<span class="tlp {k.partition(":")[2].partition("+")[0].lower()}">{_(k)}</span>', _(v[self.lang])] for k, v in tlp["labels"].items()]
        body = f'''<section class="w"><h2>{self.t("scale-admiralty")}</h2><p class="text">{self.t("scale-read")}</p>
<h3 class="part">{self.t("scale-letter")}</h3>{self._table(head, rows(s["letters"]))}
<h3 class="part">{self.t("scale-number")}</h3>{self._table(head, rows(s["numbers"]))}</section>
<section class="w" id="tlp"><h2>TLP</h2><p class="text">{self.t("tlp-intro")}</p>{self._table([("26%", self.t("tlp-label")), ("74%", self.t("tlp-who"))], labels)}
<p class="text">{self.t("tlp-ours", label=_(tlp["ours"]))} <a href="{_url(tlp["url"])}">{self.t("tlp-official")}</a></p></section>
'''
        return self._page("scales", body, sheet=False)

    def method_files(self):
        """The same lists as tables, to copy as a pattern. Both languages are in one file."""
        both = lambda phrase: [phrase or "", self.words(phrase) if phrase else ""]
        sheets = {"requirements": (["requirement", "id", "question", "question_uk", "decision", "decision_uk", "answered_by"],
                                   [[g["id"], p["id"], *both(p["question"]), *both(g.get("decision")), {"no": "a person", "partly": "partly by rules"}.get(p["answer"].partition(": ")[0], "rules")] for g in self.needs.girs for p in g["parts"]]),
                  "products": (["category", "category_uk", "in_bulletin", "product"], [[*both(c["name"]), "yes" if c.get("bulletin") else "no", w] for c in self.kinds for w in c["words"]]),
                  "sources": (["source", "kind", "grade", "url", "feed", "quiet_days", "checked"], [[self.source_name(s), group(s), s["grade"], home(s), s["url"], s.get("max_quiet", ""), s.get("checked", "")] for s in self.sources])}
        out = {}
        for page, (head, rows) in sheets.items():
            if page in self.method_shelf():
                buf = io.StringIO()
                csv.writer(buf, lineterminator="\n").writerows([head, *([_cell(v) for v in r] for r in rows)])
                out[f"data/{page}.csv"] = "\ufeff" + buf.getvalue()
        for s in (self.method.get("skills") or {}).get("list", []) if "pipeline" in self.method_shelf() else ():
            if s.get("folder"):
                out[f"data/{s['folder']}.zip"] = packed(s["folder"], s.get("adds") or {}, self.needs.folder.parent)
        return out
