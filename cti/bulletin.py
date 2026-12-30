"""The weekly bulletin that a person has approved: content/bulletins/2026-12-31.uk.md and .en.md. This module reads it, looks for mistakes, and turns it into HTML.

A small part of Markdown is allowed, and nothing else: headings, paragraphs, lists, tasks with one level below them, tables, **bold**, `file names`, links, and <details> for what may stay folded.
A file here goes to the site, so it is put here only after a person has said so. skills/cti-bulletin/references/format.md says how it is written."""
import functools
import html
import re
from collections import namedtuple
from datetime import date
from urllib.parse import urlsplit

from . import language, sources
from .content import CONTENT, read
from .fetch import host_allowed

FOLDER = "bulletins"
Words = namedtuple("Words", "pin fact queue split marks names")
Bulletin = namedtuple("Bulletin", "title blocks")       # blocks: (kind, content...), see parse()
NEWS = re.compile(r"\[(?P<title>[^\[\]]+)\]\((?P<url>[^()\s]+)\) - (?P<source>[^\[\]]+) \[(?P<mark>[A-F][1-6])\]")
LINK = re.compile(r"\[([^\[\]]+)\]\(([^()\s]+)\)")
PAGE = re.compile(r"[a-z]+\.html(#[a-z]+)?")
IOC = re.compile(r"\b(?:\d{1,3}(?:\.|\[\.\])){3}\d{1,3}\b|\b[0-9a-f]{32,}\b", re.I)
CVE = re.compile(r"CVE-\d{4}-\d{4,}")
NUMBERS = re.compile(r"\[[A-F][1-6]\]|\d+(?:\.\d+)+(?:-\w+)?")          # marks, versions and dates in figures: the same in every language
FIXED = re.compile(r"\*\*([^*]*\d{4}):\*\* (.+)")         # what was corrected and when, under the TLP label
DAY = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})$")
WHOLE = re.compile(r"(?<![\w./-])(?=[\w.]*[A-Z0-9])[A-Za-z0-9.]+(?:-[A-Za-z0-9.]*[A-Za-z0-9])+(?![\w/-])")       # a version or a number with a hyphen: a line must not end inside


@functools.lru_cache
def words():
    """The words of content/bulletin.yaml as patterns: pin, fact, queue, split, and marks: [(kind, word)]."""
    data = read("bulletin.yaml")
    try:
        both = lambda x: [w for lang in language.LANGUAGES for w in (x[lang] if isinstance(x[lang], list) else [x[lang]])]
        any_of = lambda x: "|".join(re.escape(w) for w in both(x))
        marks = [(k, w) for k, x in data["marks"].items() for w in both(x)] + [(k, w) for k in ("first", "next") for w in both(data[k])]
        return Words(pin=re.compile(rf"\*\*(?:{any_of(data['map'])}):\*\* (.+?) - (.+)"), fact=re.compile(rf"\*\*({any_of(data['facts'])}):\*\* ?(.*)", re.S),
                     queue=[(k, re.compile(rf"\*\*({any_of(data[k])})")) for k in ("first", "next")], split=re.compile(rf"[,;:(]|\. | (?:{any_of(data['between'])}) "), marks=marks, names=data["marks"])
    except (KeyError, TypeError, AttributeError) as err:
        raise SystemExit(f"bulletin.yaml needs map, first, next, between, facts and marks, each with {' and '.join(language.LANGUAGES)}: {err}") from None


def days(folder=CONTENT):
    return sorted({p.name[:10] for p in (folder / FOLDER).glob("*.md")}) if (folder / FOLDER).is_dir() else []


def covered(folder=CONTENT):
    """{address or CVE: the day of the latest bulletin it stands in}, so that the next one doesn't repeat it."""
    out = {}
    for path in sorted((folder / FOLDER).glob("*.md")):
        text = path.read_text("utf-8")
        out |= {x: path.name[:10] for x in [*(m["url"] for m in NEWS.finditer(text)), *CVE.findall(text)]}
    return out


def _cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _blocks(lines):
    """[(kind, ...)]: h2 text; news title url source mark; p text; ul, ol or todo [text]; table head rows; details summary blocks."""
    out, n = [], 0
    while n < len(lines):
        line = lines[n].rstrip()
        n += 1
        if not line.strip():
            continue
        if m := re.fullmatch(r"<details><summary>(.+)</summary>", line):
            end = next((k for k in range(n, len(lines)) if lines[k].strip() == "</details>"), None)
            if end is None:
                raise ValueError(f"<details> is not closed: {m[1]}")
            out.append(("details", m[1], _blocks(lines[n:end])))
            n = end + 1
        elif line.startswith("## "):
            out.append(("h2", line[3:].strip()))
        elif line.startswith("### "):
            m = NEWS.fullmatch(line[4:].strip())
            if not m:
                raise ValueError(f"a news heading looks like [Title](https://address) - Source [B2]: {line[4:]}")
            out.append(("news", m["title"], m["url"], m["source"], m["mark"]))
        elif m := words().pin.fullmatch(line):
            out.append(("pin", m[1], m[2]))
        elif line.startswith("#"):
            raise ValueError(f"only one title, then ## and ###: {line}")
        elif line.startswith("|"):
            rows = [_cells(line)]
            while n < len(lines) and lines[n].startswith("|"):
                rows.append(_cells(lines[n]))
                n += 1
            if len(rows) < 3 or not all(re.fullmatch(r":?-{3,}:?", c) for c in rows[1]) or len({len(r) for r in rows}) != 1:
                raise ValueError(f"a table needs a head, a line of dashes and rows with the same number of cells: {line}")
            out.append(("table", rows[0], rows[2:]))
        elif (m := re.match(r" {2,}- ", line)) and out and out[-1][0] in ("todo", "ul", "ol"):
            out[-1][1][-1] += "\n" + line[m.end():]           # a step inside the item above
        elif m := re.match(r"(- \[ \] |- |\d+\. )", line):
            kind = "todo" if m[1] == "- [ ] " else "ul" if m[1] == "- " else "ol"
            text = line[m.end():]
            if out and out[-1][0] == kind:
                out[-1][1].append(text)
            else:
                out.append((kind, [text]))
        else:
            out.append(("p", line.strip()))
    return out


def parse(text):
    lines = text.splitlines()
    if not lines or not lines[0].startswith("# "):
        raise ValueError("the first line must be the title: # ...")
    return Bulletin(lines[0][2:].strip(), _blocks(lines[1:]))


def walk(blocks):
    for b in blocks:
        yield b
        if b[0] == "details":
            yield from walk(b[2])


def news(b):
    """[(requirement, title, url, source, mark)]"""
    out, need = [], ""
    for x in b.blocks:
        if x[0] == "h2":
            need = (re.match(r"GIR-\d+", x[1]) or [""])[0]
        elif x[0] == "news":
            out.append((need, *x[1:]))
    return out


def pins(b):
    """[(requirement, short name, a few words, number of the heading)] of the news that have a line for the map."""
    out, need, n = [], "", 0
    for x in b.blocks:
        n += x[0] in ("h2", "news")
        if x[0] == "h2":
            need = (re.match(r"GIR-\d+", x[1]) or [""])[0]
        elif x[0] == "pin":
            out.append((need, x[1], x[2], n))
    return out


def anchors(b):
    """({number of a heading: its address on the page}, {number of a row: its address}). They are made of names and CVEs, so a new item doesn't move the others."""
    heads, rows, n, used = {}, {}, 0, {"main", "top", "toc", "poc", "about", "earlier", "feedback", "proof"}

    def take(name, number):
        name = number if not name or name in used else name
        used.add(name)
        return name

    latin = lambda words: "-".join(re.findall(r"[a-z0-9]+", words.lower()))
    for x in b.blocks:
        n += x[0] in ("h2", "news")
        if x[0] == "h2":
            heads[n] = "h1" if n == 1 else take(latin((re.match(r"GIR-\d+", x[1]) or [""])[0]), f"h{n}")
        elif x[0] == "news":
            heads[n] = f"h{n}"
        elif x[0] == "pin" and n:
            heads[n] = take(latin(x[1]), f"h{n}")
    for k, r in enumerate(flaws(b), 1):
        name = LINK.match(r[0])
        rows[k] = take((CVE.findall(r[2]) or [latin((name[1] if name else r[0]).split(" ")[0])])[0].lower(), f"p{k}")
    return heads, rows


def names(b):
    """The names in Latin letters from the text of each item of mentions(), in the same order, so that the archive finds a group that no title names."""
    flat = lambda x: x if isinstance(x, str) else " ".join(map(flat, x)) if isinstance(x, (list, tuple)) else ""
    texts, news = [], False
    for x in b.blocks:
        if x[0] == "h2":
            news = False
        elif x[0] == "news":
            news = True
            texts.append("")
        elif x[0] == "table":
            texts += [flat(r[1:]) for r in x[2] if len(r) > 2 and r[1]]
        elif news:
            texts[-1] += " " + flat(x[1:])
    return [" ".join(dict.fromkeys(re.findall(r"[A-Za-z][A-Za-z0-9.-]+[A-Za-z0-9]|[A-Z][A-Z0-9]", plain(x)))) for x in texts]


def mentions(b):
    """[(requirement, title, place on the page, source, address, CVEs)] of all that an issue covers: its news, then the products of its table."""
    out, need, n, row = [], "", 0, 0
    heads, rows = anchors(b)
    for x in b.blocks:
        n += x[0] in ("h2", "news")
        if x[0] == "h2":
            need = (re.match(r"GIR-\d+", x[1]) or [""])[0]
        elif x[0] == "news":
            out.append((need, x[1], heads[n], x[3], x[2], []))
        elif x[0] == "table":
            for r in (r for r in x[2] if len(r) > 2 and r[1]):
                row += 1
                name = LINK.match(r[0])
                out.append((need, name[1] if name else r[0], rows[row], urlsplit(name[2]).hostname.removeprefix("www.") if name else "", name[2] if name else "", list(dict.fromkeys(CVE.findall(LINK.sub(r"\1", r[2]))))))
    return out


def fixes(b):
    """[(day, words before the colon, what changed)] from the lines under the TLP label, the newest first."""
    found = [m for x in b.blocks if x[0] == "p" and (m := FIXED.fullmatch(x[1])) and DAY.search(m[1])]
    return sorted((("-".join(reversed(DAY.search(m[1]).groups())), m[1], m[2][0].upper() + m[2][1:]) for m in found), reverse=True)


def queue(b):
    """{number of the row: ("first" or "next", the words for it)} for the products that the main actions name, and {name in the actions: number of the row}."""
    rows, order, names = [name[1] if (name := LINK.match(r[0])) else r[0] for r in flaws(b)], {}, {}
    for text in next((x[1] for x in b.blocks if x[0] == "todo"), []):
        for key, start in words().queue:
            if not (m := start.match(text)):
                continue
            for item in (i.strip(" .*") for i in words().split.split(text[m.end():])):
                for k, row in enumerate(rows, 1):
                    if len(item) > 2 and k not in order and re.search(rf"(?<!\w){re.escape(item)}(?!\w)", row):
                        order[k] = (key, m[1])
                        names.setdefault(item, k)
    return order, names


def with_exploit(b):
    """[(number of the row, product)] of the flaws with public code."""
    return [(k, name[1]) for k, r in enumerate(flaws(b), 1) if re.search(r"\bPoC\b", " ".join(r[2:])) and (name := LINK.match(r[0]))]


def flaws(b):
    """[(the product cell, what to do, the flaw)] of the tables, without the rows that name a type."""
    return [r for x in b.blocks if x[0] == "table" for r in x[2] if len(r) > 2 and r[1]]


def problems(text, folder=CONTENT):
    """What must not reach the site."""
    try:
        b = parse(text)
    except ValueError as err:
        return [str(err)]
    out = []
    if not re.search(r"^\[TLP:CLEAR\]\(https://", text, re.M):
        out.append("the TLP label is missing: [TLP:CLEAR](https://www.first.org/tlp/)")
    if "TLP:" in text.replace("TLP:CLEAR", ""):
        out.append("only TLP:CLEAR may be published")
    if tags := set(re.findall(r"<[^>\s][^>]*>", text)) - {"<details>", "<summary>", "</summary>", "</details>"}:
        out.append(f"HTML isn't allowed: {', '.join(sorted(tags)[:3])}")
    for title, url in LINK.findall(text):
        if not url.startswith("https://") and not PAGE.fullmatch(url):
            out.append(f"a link must start with https:// or be a page of the site: {title}")
    plain = LINK.sub("", text)
    if left := [x for x in re.findall(r"\[[^\]\n]*\]", plain) if not re.fullmatch(r"\[(?:[A-F][1-6]| )\]", x)]:
        out.append(f"square brackets are for marks such as [B2] only. If the report doesn't say something, say so in words: {left[0]}")
    if found := IOC.search(plain):
        out.append(f"an indicator stands in the text; link to the report or to a collection instead: {found[0][:12]}...")
    aggregators = sources.news_hosts(folder)
    out += [f"a news site is not an original source: {title}" for _need, title, url, *_rest in news(b) if host_allowed(url, aggregators)]
    if not news(b) and not flaws(b):
        out.append("there is nothing in it: no news and no table")
    return out


def load(day, folder=CONTENT):
    """{language: Bulletin}. Stops with every mistake listed."""
    wrong, pair, texts = [], {}, {}
    try:
        date.fromisoformat(day)
    except ValueError:
        raise SystemExit(f"{FOLDER}: {day} is not a date such as 2026-12-31") from None
    for lang in language.LANGUAGES:
        path = folder / FOLDER / f"{day}.{lang}.md"
        if not path.is_file():
            wrong.append(f"{path.name} is missing: the site is in {len(language.LANGUAGES)} languages")
            continue
        texts[lang] = path.read_text("utf-8")
        found = problems(texts[lang], folder)
        wrong += [f"{path.name}: {p}" for p in found]
        if not found:
            pair[lang] = parse(texts[lang])
    if not wrong:
        for what, seen in (("news, sources and marks", [[(u, m) for _n, _t, u, _s, m in news(b)] for b in pair.values()]), ("CVEs", [sorted(set(CVE.findall(t))) for t in texts.values()]), ("marks or versions", [sorted(NUMBERS.findall(LINK.sub(r"\1", t))) for t in texts.values()]), ("sections", [[x[0] for x in b.blocks] for b in pair.values()]), ("the products to update first", [{k: key for k, (key, _w) in queue(b)[0].items()} for b in pair.values()])):
            if any(s != seen[0] for s in seen):
                wrong.append(f"{day}: the languages differ in {what}")
    if wrong:
        raise SystemExit("The bulletin has mistakes:\n" + "\n".join(f"  {w}" for w in wrong))
    return pair


# ---------- HTML ----------

def inline(text, scale=""):
    """Escaped text with links, bold and marks. A mark leads to the scale if that page is there."""
    text = re.sub(r", (?:\*\*)?(KEV|PoC)(?:\*\*)?\)", r") **\1**", text)           # the label stands after the bracket with the CVE
    out, at = "", 0
    for m in LINK.finditer(text):
        out += _plain(text[at:m.start()], scale) + f'<a{" class=cve" if CVE.fullmatch(m[1]) else ""} href="{html.escape(m[2])}">{_plain(m[1], "")}</a>'
        at = m.end()
    out = _bold(out + _plain(text[at:], scale))
    for key, word in words().marks:
        out = out.replace(f"<b>{word}</b>", f'<span class="tag {key}">{word}</span>')
    return re.sub(r"(<a class=cve [^>]*>(?:<span[^>]*>)?[^<]*(?:</span>)?</a>\)) (<span class=\"tag [^<]*</span>)", r'<span class="nb">\1 \2</span>', out)


def plain(text):
    """The words without the markup, for the feed."""
    return re.sub(r"\*\*|`", "", LINK.sub(r"\1", text))


def _plain(text, scale):
    text = WHOLE.sub(r'<span class="nb">\g<0></span>', html.escape(text))
    text = re.sub(r"`([^`]+)`", lambda m: f"<code>{re.sub('<[^>]+>', '', m[1])}</code>", text)
    return re.sub(r"\[([A-F][1-6])\]", rf'<a class="adm" href="{scale}">[\1]</a>' if scale else r"[\1]", text)


def _bold(text):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


def _item(text, scale):
    first, *steps = text.split("\n")
    return f"<span>{inline(first, scale)}" + (f'<ul class="sub">{"".join(f"<li>{inline(t, scale)}</li>" for t in steps)}</ul>' if steps else "") + "</span>"


def _steps(cell, scale=""):
    """What to do about a product, or a correction: each step that begins with a bold word gets a line of its own."""
    parts = re.split(r"(?<=[.;]) (?=\*\*)", cell)
    return "".join(f'<span class="line">{inline(p, scale)}</span>' for p in parts) if len(parts) > 1 else inline(cell, scale)


def render(b, t, scale="", tlp=""):
    """{head: the label, fixes: the corrections, parts: [(id, heading, [text or news])], toc: links to the headings}.

    t gives the texts of the site. The parts are laid out by the page, so that a look can put each on a sheet of its own."""
    (order, names), (spot, line) = queue(b), anchors(b)
    heads = [x[1] for x in walk(b.blocks) if x[0] in ("h2", "news")]
    where = {m[0]: spot[k] for k, h in enumerate(heads, 1) if (m := re.match(r"GIR-\d+", h))}          # "see GIR-2" leads there
    known = [*((name, f"#{line[k]}") for name, k in names.items()), *((name, f"#{spot[k]}") for _need, name, _words, k in pins(b))]
    short = {k: name for _need, name, _words, k in pins(b)}
    toc, parts, head, changed, n, row = [], [], "", "", 0, 0

    def linked(text):
        for name, to in sorted(known, key=lambda x: -len(x[0])):
            text = re.sub(rf"(?<![\w\[])(?:{re.escape(name)})(?![\w\]])(?![^\[\]]*\]\()", f"[{name}]({to})", text, count=1)
        return text

    def near(text, here):
        """GIR-2 in the text of another section becomes a link."""
        return re.sub(r"(?<![\w\[>])GIR-\d+(?![\w\]])(?![^\[\]]*\]\()", lambda m: f"[{m[0]}](#{where[m[0]]})" if m[0] in where and m[0] != here else m[0], text)

    def table(head_, rows, here):
        nonlocal row
        out = "".join(f'<th scope="col">{inline(c)}</th>' for c in head_)
        body = ""
        for r in rows:
            if not any(r[1:]):
                none = ":**" in r[0]          # a sentence about the types without a flaw, not a heading
                body += f'<tr class="kind{" none" if none else ""}"><th scope="rowgroup" colspan="{len(r)}">{inline(near(r[0], here))}</th></tr>\n'
                continue
            row += len(r) > 2 and bool(r[1])
            key = order.get(row) if len(r) > 2 else None
            label = f'<span class="tag {key[0]}">{html.escape(key[1])}</span>' if key else ""
            cells = "".join(f'<td data-l="{html.escape(h)}">{_steps(near(c, here), scale)}</td>' for h, c in zip(head_[1:], r[1:]))
            body += f'<tr{f" id={line[row]}" if len(r) > 2 and r[1] else ""}><th scope="row">{inline(r[0], scale)}{label}</th>{cells}</tr>\n'
        return f'<table class="t{" two" if len(head_) == 2 else ""}"><thead><tr>{out}</tr></thead><tbody>\n{body}</tbody></table>\n'

    def go(blocks, here="", first=False):
        out = ""
        for kind, *x in blocks:
            if kind == "p":
                out += f'<p class="text">{inline(near(x[0], here), scale)}</p>\n'
            elif kind == "details":
                out += f'<details class="fold"><summary>{html.escape(x[0])}</summary>{go(x[1], here)}</details>\n'
            elif kind == "table":
                if len(x[0]) > 2 and (code := with_exploit(b)):
                    links = ", ".join(f'<a href="#{line[k]}">{html.escape(name)}</a>' for k, name in code)
                    out += f'<p class="text pocs" id="poc"><span class="tag poc">PoC</span> {t("exploit-code")}: {links}</p>\n'
                out += table(*x, here)
            elif kind == "todo":
                do, facts = [i for i in x[0] if not words().fact.match(i)], [m for i in x[0] if (m := words().fact.match(i))]
                out += f'<ul class="todo">{"".join(f"<li>{_item(linked(i) if first else near(i, here), scale)}</li>" for i in do)}</ul>\n' if do else ""
                out += f'<dl class="facts">{"".join(f"<div><dt>{html.escape(m[1])}</dt><dd>{inline(near(m[2], here), scale)}</dd></div>" for m in facts)}</dl>\n' if facts else ""
            elif kind in ("ul", "ol"):
                out += f'<{kind} class="lines">' + "".join(f"<li>{_item(i, scale)}</li>" for i in x[0]) + f"</{kind}>\n"
        return out

    groups, blocks = [], list(b.blocks)
    while blocks and blocks[0][0] != "h2":           # the label and the corrections
        kind, *x = blocks.pop(0)
        if kind == "p" and (m := re.fullmatch(r"\[(TLP:CLEAR)\]\((https://[^()\s]+)\)", x[0])):
            head += f'<a class="tlp" href="{tlp or html.escape(m[2])}">{m[1]}</a>'
        elif kind == "p" and (m := FIXED.fullmatch(x[0])):
            day, first = DAY.search(m[1]), not changed          # the newest one is open: it may change what a reader has already done
            at = "d" + "-".join(reversed(day.groups())) if day else "fix"
            head += f'<a class="fixed" href="#{at}">{html.escape(m[1])}</a>' if first else ""
            changed += f'<details class="fix"{f' id="{at}"' if day or first else ""}{" open" if first else ""}><summary>{html.escape(m[1])}</summary><p>{_steps(m[2][0].upper() + m[2][1:], scale)}</p></details>\n'
        else:
            head += go([(kind, *x)])
    for x in blocks:
        if x[0] == "h2":
            groups.append((x[1], [[None, []]]))
        elif x[0] == "news":
            groups[-1][1].append([x, []])
        else:
            groups[-1][1][-1][1].append(x)
    for g, (title, items) in enumerate(groups):
        n += 1
        at, need, bodies = n, (re.match(r"GIR-\d+", title) or [""])[0], []
        toc.append(f'<li class="h2"><a href="#{spot[n]}">{html.escape(title)}</a></li>')
        for news_, inside in items:
            lead = ""
            if news_:
                n += 1
                _kind, name, url, source, mark = news_
                toc.append(f'<li class="news"><a href="#{spot[n]}">{html.escape(name)}</a></li>')
                lead = f'<h3 id="{spot[n]}"><a href="{html.escape(url)}">{html.escape(name)}</a> <span class="by">{html.escape(source)} {_plain(f"[{mark}]", scale)}</span></h3>\n'
            if lead or inside:
                text = go(inside, need, first=not g)
                if lead:            # a list of buttons read aloud tells one attack from another
                    text = re.sub(r"<summary>(.+?)</summary>", lambda m: f'<summary aria-label="{m[1]}: {html.escape(short.get(n, name))}">{m[1]}</summary>', text)
                bodies.append(lead + text)
        shown = f'<span class="gir">{need}.</span> {html.escape(title[len(need):].lstrip(". "))}' if need else html.escape(title)
        parts.append((spot[at], f'<h2 id="{spot[at]}">{shown}</h2>\n', bodies))
    return {"head": head, "fixes": changed, "parts": parts, "toc": f'<ul class="toc">{"".join(toc)}</ul>'}
