"""The pages that show how the programme is built, as a book: see book.py for its texts. The steps, requirements, products, sources and scales in it are made from the same files that the program works by, so they can't drift apart."""
import csv
import html
import io
import json
import re
import zipfile
from urllib.parse import urlsplit

from . import book, bulletin, language, sources
from .content import ENGINE, read
from .guide import _, _host, _url
from .landscape import _cell

PARTS = ("pipeline", "requirements", "products", "collection", "sources", "scales")       # each needs its own approval. "pipeline" is the book itself with its texts
OTHERS = ("brief", "feedback", "tlp")       # the newest bulletin, the form for readers, and the labels among the scales
WHO = ("rules", "ai", "person")
MARKS = {"sources", "girs", "types"}
GROUPS = ("team", "vendor", "social", "news", "data")
CELL = re.compile(r'<a href="([a-z]+)\.html#([a-z]+)">(.*?)</a>')


def load(folder):
    """method.yaml, or nothing: a copy can do without these pages."""
    if not (folder / "method.yaml").is_file():
        return {}
    data = read("method.yaml", folder)
    pair = lambda v, kind: isinstance(v, dict) and set(v) == set(language.LANGUAGES) and all(isinstance(x, kind) and x for x in v.values())
    two = lambda v: pair(v, list) and all(len(x) == 2 for x in v.values())
    for page in PARTS:
        p = data.get(page)
        if not isinstance(p, dict) or not all(map(two, p.get("how") or [None])) or page != "pipeline" and (not pair(p.get("title"), str) or not pair(p.get("intro"), str)):
            raise SystemExit(f"method.yaml: {page} needs title, intro and how, each in {' and '.join(language.LANGUAGES)}; a step in how is a rule and why. The pipeline has its words in book/ and needs only how")
    cycle = data.get("cycle") or {}
    phases = [p.get("key") for p in cycle.get("phases") or []]
    if not phases or not all(isinstance(k, str) and re.fullmatch("[a-z]+", k) and k not in ("book", "foreword", "appendix") for k in phases) or not pair(cycle.get("title"), str) or not all(set(p) == {"key", "name", "what"} and pair(p["name"], str) and pair(p["what"], str) for p in cycle["phases"]):
        raise SystemExit("method.yaml: cycle needs title and phases, each with key (a word in small letters), name and what")
    flow = data["pipeline"]
    if flow.get("feedback") and (not pair(flow["feedback"], str) or not all(u.startswith("https://") for u in flow["feedback"].values())):
        raise SystemExit("method.yaml: feedback of the pipeline needs an https address in each language")
    if not str(flow.get("report") or "https://").startswith("https://"):
        raise SystemExit("method.yaml: report of the pipeline must start with https://")
    for s in flow.get("steps") or [{}]:
        if not isinstance(s, dict) or set(s) != {"name", "phase", "by", "what", "without", "see"} or s["phase"] not in phases or not all(pair(s[k], str) for k in ("name", "what", "without")) or not s["by"] or set(s["by"]) - set(WHO) \
                or not all(x in (*PARTS[1:], *OTHERS) or (ENGINE / x).is_file() or (folder.parent / x).is_file() for x in s["see"]) or any(set(re.findall(r"{(\w+)}", t)) - MARKS for t in s["what"].values()):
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
    if rest and (not pair(rest.get("title"), str) or not all(set(x) <= {"key", "url", *language.LANGUAGES} and re.fullmatch("[a-z]+", x.get("key", "x")) and pair({k: v for k, v in x.items() if k in language.LANGUAGES}, list)
                                                             and len({len(x[k]) for k in language.LANGUAGES}) == 1 and len(x["en"]) > 1 for x in rest.get("steps") or [{}])):
        raise SystemExit("method.yaml: follow needs title and steps, each a rule, why, and more paragraphs if you like. A step may have url, and key: an address of its own")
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


def packed(name, root):
    """A skill as a ZIP file with its folder at the top. The same files always give the same bytes."""
    root = (root if (root / "skills" / name).is_dir() else ENGINE) / "skills"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(p for p in (root / name).rglob("*") if p.is_file()):
            z.writestr(zipfile.ZipInfo(path.relative_to(root).as_posix(), (1980, 1, 1, 0, 0, 0)), path.read_bytes(), zipfile.ZIP_DEFLATED)
    return buf.getvalue()


class Method:
    """The part of site.Site that builds these pages."""

    def prepare_method(self, folder):
        self.method = load(folder)
        self.sources = sorted(sources.load_config(folder)[0], key=lambda s: (GROUPS.index(group(s)), s["grade"], self.source_name(s).lower())) if self.method else []
        self.kinds = read("products.yaml", folder, list) if self.method and (folder / "products.yaml").is_file() else []
        self.book, self.at, self.pictures = {}, {}, folder / book.FOLDER / "img"
        if not self.method:
            return
        self.phases = {p["key"]: p for p in self.method["cycle"]["phases"]}
        own = {s["key"]: "follow" for s in (self.method["products"].get("follow") or {}).get("steps", ()) if s.get("key")}
        self.book = book.load(folder, list(self.phases), own)
        for page, pair in self.book.items():            # address: (page, what must be approved for it)
            for s in pair["en"].sections:
                if s.id and s.id not in ("steps", "skills"):
                    self.at.setdefault(s.id, (page, book.KEYS.get(s.id, book.WHOLE)))
        self.at |= {a: self.at[part] for a, part in own.items() if part in self.at}

    @staticmethod
    def source_name(s):
        return s.get("name") or urlsplit(s["url"]).hostname.removeprefix("www.")

    def method_shelf(self):
        """The parts that are approved and have something to show."""
        there = {"pipeline": True, "collection": True, "requirements": self.needs.girs, "products": self.kinds, "sources": self.sources, "scales": True}
        return [p for p in PARTS if self.method and there[p] and self.page_ok(p)]

    def chapters(self):
        """[(page, its name on a bookmark)]: the whole book, or only the chapters with an approved part."""
        shelf = self.method_shelf()
        if not shelf:
            return []
        there = [p for p in self.book if book.WHOLE in shelf or any(book.KEYS.get(s.id) in shelf for s in self.book[p]["en"].sections)]
        numbers = {k: n for n, k in enumerate(self.phases, 1)}
        return [(p, f'{numbers[p]}. {_(self.phases[p]["name"][self.lang])}' if p in numbers else self.t("base-" + p)) for p in there]

    def place(self, name):
        """The address of a part, or of a heading in the book, or "" if it isn't on the site."""
        if name == book.WHOLE:
            return self.link("book") if name in self.method_shelf() else ""
        page, key = self.at.get(name, ("", ""))
        return self.link(f"{page}#{name}") if key in self.method_shelf() else ""

    def method_pages(self):
        pages = [p for p, _name in self.chapters()]
        return {**{p: self.book_page(p) for p in pages}, **({p: self.moved(p) for p in self.method_shelf()} if pages else {})}

    def moved(self, part):
        """Before the book each part was a page of its own, and bulletins and other sites link to it. That address now leads to the right place in the book."""
        to = self.place(part)
        old = {"follow", "tlp"} & set(self.at) if part in ("products", "scales") else set()
        inside = {x: self.place(x) for x in sorted(old) if self.place(x)} | ({p: self.link(p) for p in self.phases} if part == book.WHOLE else {})
        head = f'''<meta name="robots" content="noindex">
<link rel="canonical" href="{to}">
<noscript><meta http-equiv="refresh" content="0; url={to}"></noscript>
<script src="{"../" if self.lang == "en" else ""}moved.js" data-to="{to}" data-parts="{_(json.dumps(inside))}"></script>
'''
        return self.shell(part, self.t("moved"), f'<div class="w top"><h1>{self.t("moved")}</h1><p><a href="{to}">{self.t("moved-to")}</a></p></div>\n', head=head)

    # ---------- a page of the book ----------

    def words_of(self, text):
        """A line of the book as HTML. A link to a part that isn't on the site stays as plain words."""
        out = bulletin.inline(text, self.place("scales"))
        return CELL.sub(lambda m: m[0] if self.place(m[2]) else m[3], out)

    def sections_of(self, page):
        """[(address, heading, short name, HTML)] of a page. HTML is None for an address inside the section before."""
        out, shelf = [], self.method_shelf()
        for s in self.book[page][self.lang].sections:
            if s.id in book.KEYS:
                if book.KEYS[s.id] in shelf:
                    out += getattr(self, f"{s.id}_part")(page, *s.items[0][1:])
            elif book.WHOLE in shelf:
                out.append((s.id, _(s.title), _(s.short), "".join(self._item(*x) for x in s.items)))
        return out

    def _item(self, kind, *x):
        if kind == "h3":
            return f'<h3 class="part">{self.words_of(x[0])}</h3>\n'
        if kind == "quote":
            return f'<blockquote class="say"><p>{self.words_of(x[0])}</p>{f"<cite>{self.words_of(x[1])}</cite>" if x[1] else ""}</blockquote>\n'
        if kind == "picture":
            return self.picture(*x)
        if kind in ("cycle", "contents"):
            return getattr(self, kind)()
        if kind == "rows":
            line = lambda i: re.fullmatch(r"\*\*([^*]+?):?\*\* (.+)", i, re.S)
            return '<dl class="facts rows">' + "".join(f"<div><dt>{_(m[1])}</dt><dd>{self.words_of(m[2])}</dd></div>" for i in x[0] if (m := line(i))) + "</dl>\n"
        if kind == "bars":
            return f'<ul class="bars n{len(x[0])}">' + "".join(f'<li><span>{self.words_of(a)}</span><i><i style="width:{_(v)}"></i></i><b>{_(v)}</b></li>' for a, v in x[0]) + "</ul>\n"
        if kind in ("pyramid", "chain"):
            return f'<ol class="{kind} n{len(x[0])}">' + "".join(f"<li><b>{self.words_of(a)}</b> <span>{self.words_of(b)}</span></li>" for a, b in x[0]) + "</ol>\n"
        if kind == "table":
            head = [html.escape(h) for h in x[0]]
            top = "".join(f'<th scope="col"{' style="width:22%"' if not k else ""}>{h}</th>' for k, h in enumerate(head))
            rows = "".join(f'<tr><th scope="row">{self.words_of(r[0])}</th>' + "".join(f'<td data-l="{h}">{self.words_of(c)}</td>' for h, c in zip(head[1:], r[1:])) + "</tr>\n" for r in x[1])
            return f'<table class="t{" two" if len(head) == 2 else ""}"><thead><tr>{top}</tr></thead><tbody>\n{rows}</tbody></table>\n'
        if kind in ("ul", "ol"):
            return f'<{kind} class="lines">' + "".join(f"<li>{self.words_of(i)}</li>" for i in x[0]) + f"</{kind}>\n"
        return f'<p class="text">{self.words_of(x[0])}</p>\n'

    def picture(self, file, what, whose, words=""):
        up = "../" if self.lang == "en" else ""
        return f'<figure class="plate"><img src="{up}{book.FOLDER}/{file}" alt="{_(what)}"{book.size(self.pictures / file)} loading="lazy"><figcaption>{f"<b>{_(words)}</b> " if words else ""}<span>{_(whose)}</span></figcaption></figure>\n'

    def cycle(self):
        """The phases in order. A look can put them in a ring."""
        items = "".join(f'<li class="c-{k}"><a href="{self.link(k)}">{n}. {_(p["name"][self.lang])}</a></li>' for n, (k, p) in enumerate(self.phases.items(), 1))
        return f'<nav aria-label="{_(self.method["cycle"]["title"][self.lang])}"><ol class="cycle">{items}</ol></nav>\n'

    def contents(self):
        out, line = "", lambda p: f'<p class="toc-more"><a href="{self.link(p)}"><b>{self.t("base-" + p)}.</b> {self.t("about-" + p)}</a></p>\n'
        for (page, name) in self.chapters():
            if page in self.phases:
                inside = " ".join(f'<a href="{self.link(f"{page}#{at}")}">{short}</a>' for at, _title, short, _body in self.sections_of(page) if short)
                out += f'<li><h3><a href="{self.link(page)}">{name}</a></h3><p>{_(self.phases[page]["what"][self.lang])}</p>{f"<p class=sub-toc>{inside}</p>" if inside else ""}</li>\n'
        return f'{line("foreword")}<ol class="toc-book">\n{out}</ol>\n{line("appendix")}'

    def book_page(self, page):
        own, tabs = self.book[page][self.lang], self.chapters()
        parts, pages = self.sections_of(page), [p for p, _name in tabs]
        phase = self.phases.get(page)
        title, lead = (_(phase["name"][self.lang]), _(phase["what"][self.lang])) if phase else (_(own.title), self.words_of(own.lead))
        over = self.t("chapter", n=list(self.phases).index(page) + 1) if phase else self.t("base-foreword") if page == "foreword" else ""
        body = f'<div class="w top opening c-{page}">{f"<p class=chap>{over}</p>" if over else ""}<h1>{title}</h1>{f"<p>{lead}</p>" if lead else ""}</div>\n'
        links = " ".join(f'<a href="#{at}">{name}</a>' for at, name, _short, _body in parts if at and name)
        if page not in ("book", "foreword") and links.count("<a ") > 1:
            body += f'<nav class="w inside" aria-label="{self.t("inside")}"><b>{self.t("inside")}:</b> {links}</nav>\n'
        for at, name, _short, inside in parts:
            if inside is not None:
                body += f'<section class="w"{f" id={at}" if at else ""}>{f"<h2>{name}</h2>" if name else ""}{inside}</section>\n'
        k, name = pages.index(page), lambda p: _(self.phases[p]["name"][self.lang]) if p in self.phases else self.t("base-" + p)
        turn = [("back", pages[k - 1])] if k else []
        turn += [("again", next(iter(self.phases)))] if page == list(self.phases)[-1] and next(iter(self.phases)) in pages[:k] else []
        turn += [("next", pages[k + 1])] if k + 1 < len(pages) else []
        if turn:
            body += f'<nav class="w turn-page" aria-label="{self.t("turn")}">' + "".join(f'<a class="{how.replace("back", "prev")}" href="{self.link(p)}"><span class="s">{self.t("turn-" + how)}</span> {name(p)}</a>' for how, p in turn) + "</nav>\n"
        return self.shell(page, html.unescape(title), body)

    # ---------- the parts made from the program's lists ----------

    def _how(self, part, key):
        steps = "".join(f"<li><b>{_(rule)}</b> {_(why)}</li>" for rule, why in (h[self.lang] for h in self.method[part]["how"]))
        up = "../" if self.lang == "en" else ""
        get = f'<p class="text"><a href="{up}data/{part}.csv">{self.t("method-csv")}</a></p>' if part in ("requirements", "products", "sources") else ""
        return (f'<h3 class="part">{self.t(key)}</h3>' if key else "") + f'<ol class="lines">{steps}</ol>{get}\n'

    def _own(self, part):
        return _(self.method[part]["title"][self.lang]), f'<p class="text">{_(self.method[part]["intro"][self.lang])}</p>\n'

    def _goes(self, page):
        """(address, name) of a page of the cycle, or None if it isn't on the site."""
        if page == "brief":
            return (self.link("index"), self.t("weekly-brief")) if self.issues else None
        if page == "feedback":
            to = self.method["pipeline"].get("feedback")
            return (_url(to[self.lang]), self.t("feedback-link")) if to else None
        to = self.place(page)
        return (to, self.t("base-" + page)) if to else None

    @staticmethod
    def _table(head, rows, kind=""):
        """head: [(width, title)], rows: [[cell]] where the first cell names the row. The titles stand by the cells on a phone."""
        top = "".join(f'<th scope="col" style="width:{w}">{t}</th>' for w, t in head)
        line = lambda r: f'<tr><th scope="row">{r[0]}</th>' + "".join(f'<td data-l="{t}">{c}</td>' for (_w, t), c in zip(head[1:], r[1:])) + "</tr>\n"
        return f'<table class="t{" two" if len(head) == 2 else ""}{f" {kind}" if kind else ""}"><thead><tr>{top}</tr></thead><tbody>\n{"".join(map(line, rows))}</tbody></table>'

    def steps_part(self, page):
        flow, repo = self.method["pipeline"], self.method["pipeline"].get("repo", "").rstrip("/")
        n = {"sources": len(self.sources), "girs": len(self.needs.girs), "types": sum(bool(c.get("bulletin")) for c in self.kinds)}
        steps = ""
        for s in flow["steps"]:
            if s["phase"] != page:
                continue
            who = "".join(f'<span class="tag by-{k}">{self.t("by-" + k)}</span>' for k in s["by"])
            see = [f'<a href="{to[0]}">{to[1]}</a>' for x in s["see"] if x in (*PARTS, *OTHERS) and (to := self._goes(x))] + [f'<a href="{_url(repo)}/blob/main/{_(x)}"><code>{_(x)}</code></a>' for x in s["see"] if x not in (*PARTS, *OTHERS) and repo]
            steps += f'''<li><h3>{_(s["name"][self.lang])}</h3><p class="who"><span class="s">{self.t("flow-who")}:</span> {who}</p><p>{_(s["what"][self.lang].format(**n))}</p><p class="s">{_(s["without"][self.lang])}</p>{f'<p class="s">{self.t("flow-see")}: {", ".join(see)}</p>' if see else ""}</li>
'''
        return [("steps", self.t("flow-here"), "", f"<ol class=\"flow\" style='--n:\"{list(self.phases).index(page) + 1}.\"'>\n{steps}</ol>\n")] if steps else []

    def build_part(self, _page):
        return [("build", self.t("flow-how"), "", self._how("pipeline", ""))]

    def skills_part(self, page):
        own, rows = self.method.get("skills") or {}, []
        up, repo = "../" if self.lang == "en" else "", self.method["pipeline"].get("repo", "").rstrip("/")
        for s in own.get("list", ()):
            if s["phase"] != page:
                continue
            get = f'<a href="{_url(s["url"])}">{_(_host(s["url"]))}</a>' if s.get("url") else f'<a href="{up}data/{s["folder"]}.zip">{self.t("skill-zip")}</a>' + (f', <a href="{_url(repo)}/blob/main/skills/{s["folder"]}/SKILL.md">{self.t("skill-read")}</a>' if repo else "")
            rows.append((f'<code>{_(s["name"])}</code>', _(s["what"][self.lang]), f'{_(s["by"])}: {get}' if s.get("by") else get))
        table = self._table([(w, self.t(f"skill-{k}")) for k, w in (("name", "30%"), ("what", "44%"), ("get", "26%"))], rows)
        return [("skills", _(own["title"][self.lang]), "", f'<p class="text">{_(own["intro"][self.lang])}</p>{table}\n')] if rows else []

    def ask_part(self, page):
        """The same invitation as under each bulletin."""
        inside = self.asking(page)
        return [("ask", self.t("feedback-title"), "", inside)] if inside else []

    def requirements_part(self, _page):
        title, body = self._own("requirements")
        body += f'<p class="text"><b>{self.t("req-default")}</b></p>\n'
        for g in self.needs.girs:
            facts = "".join(f"<br><b>{self.t(key)}:</b> {_(self.say(g[field]))}" for key, field in (("req-decision", "decision"), ("req-test", "test")) if g.get(field))
            rows = ""
            for p in g["parts"]:
                how, _sep, why = p["answer"].partition(": ")
                but = f'<span class="but"><b>{self.t("answer-" + how)}.</b> {_(self.say(why))}</span>' if how in ("no", "partly") else ""
                rows += f'<li><span class="s">{_(p["id"])}</span> <span>{_(self.say(p["question"]))}{but}</span></li>\n'
            body += f'<h3 class="part">{_(g["id"])}. {_(self.say(g["name"]))}</h3><p class="text">{_(self.say(g["question"]))}{facts}</p><ul class="eei">\n{rows}</ul>\n'
        return [("requirements", title, self.t("base-requirements"), body + self._how("requirements", "req-how"))]

    def products_part(self, _page):
        title, body = self._own("products")
        for inside in (True, False):
            some = [c for c in self.kinds if bool(c.get("bulletin")) == inside]
            if some:
                key = "products-in" if inside else "products-out"
                table = self._table([("26%", self.t("products-kind")), ("74%", self.t("products-names"))], [[_(self.say(c["name"])), _(", ".join(c["words"]))] for c in some], "wide-only")
                folds = "".join(f'<details class="fold"><summary>{_(self.say(c["name"]))}, {len(c["words"])}</summary><p>{_(", ".join(c["words"]))}</p></details>\n' for c in some)         # the same on a phone, where the table would be a wall of names
                body += f'<h3 class="part">{self.t(key)}</h3><p class="text">{self.t(key + "-note")}</p>{table}<div class="phone-only">{folds}</div>\n'
        return [("products", title, self.t("base-products"), body + self._how("products", "products-how"))]

    def follow_part(self, _page):
        own, steps, more = self.method["products"].get("follow"), "", []
        if not own:
            return []
        for s in own["steps"]:
            rule, why, *rest = s[self.lang]
            link = f' <a href="{_url(s["url"])}">{_(_host(s["url"]))}</a>' if s.get("url") else ""
            steps += f'<li{f" id={s["key"]}" if s.get("key") else ""}><b>{_(rule)}</b> {_(why)}{link}{"".join(f"<p>{_(x)}</p>" for x in rest)}</li>'
            more += [(s["key"], _(rule.rstrip(".")), _(rule.rstrip(".")), None)] if s.get("key") else []
        title = _(own["title"][self.lang])
        return [("follow", title, title, f'<ol class="lines">{steps}</ol>\n'), *more]

    def sources_part(self, _page):
        title, body = self._own("sources")
        for k in GROUPS:
            rows = [[f'<a href="{_url(home(s))}">{_(self.source_name(s))}</a>', f'<span class="rate">{s["grade"]}</span>', self.day(s["checked"].isoformat()) if s.get("checked") else self.t("source-unchecked")] for s in self.sources if group(s) == k]
            if rows:
                body += f'<details class="fold"{" open" if "<details" not in body else ""}><summary>{self.t("sources-" + k)}, {len(rows)}</summary><p class="text">{self.t(f"sources-{k}-note")}</p>{self._table([("60%", self.t("source")), ("18%", self.t("rating")), ("22%", self.t("source-checked"))], rows, "listed")}</details>\n'
        return [("sources", title, self.t("base-sources"), body + self._how("sources", "sources-how"))]

    def collection_part(self, _page):
        c = self.method["collection"]
        title, intro = self._own("collection")
        ways = [[_(w[0]), *map(_, w[1:])] for w in (w[self.lang] for w in c["ways"])]
        words = [[_(w["name"]), _(w["what"][self.lang]) + '<span class="s">' + ", ".join(f'<a href="{_url(u)}">{_(n)}</a>' for n, u in w["links"].items()) + "</span>"] for w in c["words"]]
        stages = "".join(f"<li><h3>{_(name)}</h3><p>{_(why)}</p></li>" for name, why in (s[self.lang] for s in c["stages"]))
        return [("collection", title, title, f'''{intro}<h3 class="part">{self.t("coll-stages")}</h3><ol class="flow small">{stages}</ol>
<h3 class="part">{self.t("coll-ways")}</h3>{self._table([("20%", self.t("coll-way")), ("30%", self.t("coll-gives")), ("28%", self.t("coll-when")), ("22%", self.t("coll-here"))], ways)}
<h3 class="part">{self.t("coll-words")}</h3>{self._table([("18%", self.t("coll-word")), ("82%", self.t("scale-means"))], words)}
{self._how("collection", "coll-how")}''')]

    def scales_part(self, _page):
        s = self.method["scales"]
        rows = lambda marks: [[f'<span class="rate">{k}</span>', _(means), _(ours)] for k, (means, ours) in ((k, v[self.lang]) for k, v in sorted(marks.items()))]
        head = [("12%", self.t("rating")), ("30%", self.t("scale-means")), ("58%", self.t("scale-ours"))]
        title = self.t("base-scales")
        return [("scales", title, title, f'''<p class="text">{self.t("scale-read")}</p>
<h3 class="part">{self.t("scale-letter")}</h3>{self._table(head, rows(s["letters"]), "rates")}
<h3 class="part">{self.t("scale-number")}</h3>{self._table(head, rows(s["numbers"]), "rates")}
'''), ("use", self.t("scale-how"), "", self._how("scales", ""))]

    def tlp_part(self, _page, *picture):
        tlp = self.method["scales"]["tlp"]
        labels = [[f'<span class="tlp {k.partition(":")[2].partition("+")[0].lower()}">{_(k)}</span>', _(v[self.lang])] for k, v in tlp["labels"].items()]
        return [("tlp", self.t("tlp-title"), self.t("base-tlp"), f'''{self.picture(*picture) if picture and book.WHOLE in self.method_shelf() else ""}<p class="text">{self.t("tlp-intro")}</p>{self._table([("26%", self.t("tlp-label")), ("74%", self.t("tlp-who"))], labels)}
<p class="text">{self.t("tlp-ours", label=_(tlp["ours"]))} <a href="{_url(tlp["url"])}">{self.t("tlp-official")}</a></p>
''')]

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
                out[f"data/{s['folder']}.zip"] = packed(s["folder"], self.needs.folder.parent)
        return out
