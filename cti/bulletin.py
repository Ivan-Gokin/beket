"""The weekly bulletin that a person has approved: content/bulletins/2026-12-31.uk.md and .en.md. This module reads it, looks for mistakes, and turns it into HTML.

A small part of Markdown is allowed, and nothing else: headings, paragraphs, lists, tasks, tables, **bold**, links, and <details> for what may stay folded.
A file here goes to the site, so it is put here only after a person has said so. skills/cti-bulletin/references/format.md says how it is written."""
import html
import re
from collections import namedtuple
from datetime import date

from . import language, sources
from .content import CONTENT
from .fetch import host_allowed

FOLDER = "bulletins"
Bulletin = namedtuple("Bulletin", "title blocks")       # blocks: (kind, content...), see parse()
NEWS = re.compile(r"\[(?P<title>[^\[\]]+)\]\((?P<url>[^()\s]+)\) - (?P<source>[^\[\]]+) \[(?P<mark>[A-F][1-6])\]")
LINK = re.compile(r"\[([^\[\]]+)\]\(([^()\s]+)\)")
PAGE = re.compile(r"[a-z]+\.html(#[a-z]+)?")
IOC = re.compile(r"\b(?:\d{1,3}(?:\.|\[\.\])){3}\d{1,3}\b|\b[0-9a-f]{32,}\b", re.I)
BOX = '<span class="box" aria-hidden="true"></span>'
CVE = re.compile(r"CVE-\d{4}-\d{4,}")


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


def main_things(b):
    """(heading, [what to do]) from the top of the bulletin, for the front page."""
    head = ""
    for x in b.blocks:
        if x[0] == "h2" and head or x[0] == "news":
            break
        if x[0] == "h2":
            head = x[1]
        elif x[0] == "todo":
            return head, x[1]
    return "", []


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
    aggregators = [h for s in sources.load_config(folder)[0] if s.get("section") == "news" for h in s["hosts"]] if (folder / "sources.yaml").is_file() else []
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
        for what, seen in (("news, sources and marks", [[(u, m) for _n, _t, u, _s, m in news(b)] for b in pair.values()]), ("CVEs", [sorted(set(CVE.findall(t))) for t in texts.values()]), ("sections", [[x[0] for x in b.blocks] for b in pair.values()])):
            if any(s != seen[0] for s in seen):
                wrong.append(f"{day}: the languages differ in {what}")
    if wrong:
        raise SystemExit("The bulletin has mistakes:\n" + "\n".join(f"  {w}" for w in wrong))
    return pair


# ---------- HTML ----------

def inline(text, scale=""):
    """Escaped text with links, bold and marks. A mark leads to the scale if that page is there."""
    out, at = "", 0
    for m in LINK.finditer(text):
        out += _plain(text[at:m.start()], scale) + f'<a{" class=cve" if CVE.fullmatch(m[1]) else ""} href="{html.escape(m[2])}">{_plain(m[1], "")}</a>'
        at = m.end()
    return _bold(out + _plain(text[at:], scale))


def _plain(text, scale):
    text = html.escape(text)
    return re.sub(r"\[([A-F][1-6])\]", rf'<a class="adm" href="{scale}">[\1]</a>' if scale else r"[\1]", text)


def _bold(text):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


def render(b, scale=""):
    """(contents, body): the contents are links to the headings."""
    toc, n = [], 0

    def go(blocks):
        nonlocal n
        out = ""
        for kind, *x in blocks:
            if kind in ("h2", "news"):
                n += 1
                toc.append(f'<li class="{kind}"><a href="#h{n}">{html.escape(x[0])}</a></li>')
                out += f'<h2 id="h{n}">{html.escape(x[0])}</h2>\n' if kind == "h2" else \
                    f'<h3 id="h{n}"><a href="{html.escape(x[1])}">{html.escape(x[0])}</a> <span class="by">{html.escape(x[2])} {_plain(f"[{x[3]}]", scale)}</span></h3>\n'
            elif kind == "p":
                out += f'<p class="text">{inline(x[0], scale)}</p>\n'
            elif kind == "details":
                out += f'<details class="fold"><summary>{html.escape(x[0])}</summary>{go(x[1])}</details>\n'
            elif kind == "table":
                head = "".join(f'<th scope="col">{inline(c)}</th>' for c in x[0])
                rows = "".join(f'<tr class="kind"><th scope="rowgroup" colspan="{len(r)}">{inline(r[0])}</th></tr>\n' if not any(r[1:]) else
                               f'<tr><th scope="row">{inline(r[0], scale)}</th>' + "".join(f'<td data-l="{html.escape(h)}">{inline(c)}</td>' for h, c in zip(x[0][1:], r[1:])) + "</tr>\n" for r in x[1])
                out += f'<table class="t"><thead><tr>{head}</tr></thead><tbody>\n{rows}</tbody></table>\n'
            else:
                tag = "ol" if kind == "ol" else "ul"
                box = BOX if kind == "todo" else ""
                out += f'<{tag} class="{"todo" if kind == "todo" else "lines"}">' + "".join(f"<li>{box}<span>{inline(t, scale)}</span></li>" if box else f"<li>{inline(t, scale)}</li>" for t in x[0]) + f"</{tag}>\n"
        return out

    body = go(b.blocks)
    return f'<ul class="toc">{"".join(toc)}</ul>', body
