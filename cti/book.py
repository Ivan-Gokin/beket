"""The method as a book: contents, a foreword, a chapter for each phase of the intelligence cycle, and appendices.

The text is in content/book/<page>.<language>.md, in the same small part of Markdown as a bulletin. Lines in braces put in what the program knows:
  {steps} {requirements} {products} {follow} {sources} {collection} {scales} {tlp} {skills} {ask} {build}      a section made from the program's own lists
  {cycle} {contents}                                                                                          the phases, and the contents of the book
  {bars} {pyramid} {chain} before a table of two columns, {rows} before a list whose items begin in bold      another shape for it
  {picture: file; what it shows; whose it is; words under it}                                                 a picture from content/book/img/
A heading takes an address and a short name for the contents: ## Heading {#address: Short name}. A chapter is named after its phase in method.yaml."""
import re
import struct
from collections import namedtuple

from . import bulletin, language

FOLDER = "book"
WHOLE = "pipeline"          # the approval in my_site.yaml that opens the book and its texts
KEYS = {"steps": WHOLE, "skills": WHOLE, "ask": WHOLE, "build": WHOLE, "requirements": "requirements", "products": "products", "follow": "products", "sources": "sources", "collection": "collection", "scales": "scales", "tlp": "scales"}       # what approves a part
INSIDE = ("cycle", "contents")
SHAPES = ("bars", "pyramid", "chain", "rows")
HEADING = re.compile(r"## (?P<title>.+?) \{#(?P<id>[a-z]+)(?:: (?P<short>[^{}]+))?\}")
LINE = re.compile(r"\{(\w+)(?:: ([^{}]+))?\}")
Page = namedtuple("Page", "title lead sections")
Section = namedtuple("Section", "id title short items")     # items: (kind, content...). A part of KEYS is a section with that part alone


def order(phases):
    return ["book", "foreword", *phases, "appendix"]


def parse(text):
    """A page of the book. Raises ValueError with what is wrong."""
    lines = text.splitlines()
    if not lines or not lines[0].startswith("# "):
        raise ValueError("the first line must be the title: # ...")
    out, plain, shape, n = [Section("", "", "", [])], [], "", 1

    def flush():
        nonlocal shape
        blocks = bulletin._blocks(plain)
        plain.clear()
        if shape:
            first = blocks.pop(0) if blocks else (None,)
            if first[0] != ("ul" if shape == "rows" else "table") or shape != "rows" and len(first[1]) != 2 or shape == "rows" and not all(re.match(r"\*\*[^*]+\*\* ", i) for i in first[1]):
                raise ValueError(f"after {{{shape}}} comes " + ("a list whose items begin in bold" if shape == "rows" else "a table with two columns"))
            out[-1].items.append((shape, first[1] if shape == "rows" else first[2]))
            shape = ""
        out[-1].items.extend(blocks)

    while n < len(lines):
        line = lines[n].rstrip()
        n += 1
        if m := LINE.fullmatch(line):
            name, more = m[1], [x.strip() for x in (m[2] or "").split(";")] if m[2] else []
            flush()
            if name in KEYS:
                out += [Section(name, "", "", [(name, *more)]), Section("", "", "", [])]
            elif name in INSIDE:
                out[-1].items.append((name,))
            elif name == "picture" and len(more) in (3, 4):
                out[-1].items.append((name, *more))
            elif name in SHAPES:
                shape = name
            else:
                raise ValueError(f"I don't know this line: {line}")
        elif line.startswith("## "):
            flush()
            if not (m := HEADING.fullmatch(line)):
                raise ValueError(f"a heading needs an address: ## Heading {{#address}}: {line}")
            out.append(Section(m["id"], m["title"], m["short"] or "", []))
        elif line.startswith("### "):
            flush()
            out[-1].items.append(("h3", line[4:].strip()))
        elif line.startswith("> "):
            flush()
            quote = [line[2:]]
            while n < len(lines) and lines[n].startswith("> "):
                quote.append(lines[n][2:])
                n += 1
            out[-1].items.append(("quote", " ".join(q for q in quote if not q.startswith("- ")), " ".join(q[2:] for q in quote if q.startswith("- "))))
        elif "{" in line or "}" in line:
            raise ValueError(f"braces stand on a line of their own: {line}")
        else:
            plain.append(line)
    flush()
    lead = out[0].items.pop(0)[1] if out[0].items and out[0].items[0][0] == "p" else ""
    if any(s.items and not s.id and k for k, s in enumerate(out)):
        raise ValueError("text after a part in braces needs a heading of its own")
    ids = [s.id for s in out if s.id]
    if twice := sorted({x for x in ids if ids.count(x) > 1}):
        raise ValueError(f"the address #{twice[0]} stands there twice")
    return Page(lines[0][2:].strip(), lead, [s for s in out if s.items])


def load(folder, phases, anchors):
    """{page: {language: Page}}. Stops with every mistake listed. anchors: addresses that the parts themselves add, {address: part}."""
    pages, wrong = {}, []
    for page in order(phases):
        for lang in language.LANGUAGES:
            path = folder / FOLDER / f"{page}.{lang}.md"
            try:
                pages.setdefault(page, {})[lang] = parse(path.read_text("utf-8"))
            except FileNotFoundError:
                wrong.append(f"{path.name} is missing")
            except ValueError as err:
                wrong.append(f"{path.name}: {err}")
    if not wrong:
        shape = lambda p: [(s.id, bool(s.short), [(i[0], len(i[-1]) if isinstance(i[-1], list) else i[1:2] if i[0] == "picture" else 0) for i in s.items]) for s in p.sections]
        wrong += [f"{page}: the languages differ in their headings, parts or lists" for page, pair in pages.items() if len({str(shape(p)) for p in pair.values()}) > 1]
        parts = [s.id for pair in pages.values() for s in pair["en"].sections if s.id in KEYS and s.id not in ("steps", "skills")]
        wrong += [f"{{{x}}} stands in the book twice" for x in sorted({x for x in parts if parts.count(x) > 1})]
        known = {page: {s.id for s in pair["en"].sections} | {a for a, part in anchors.items() if part in {s.id for s in pair["en"].sections}} for page, pair in pages.items()}
        for page in pages:
            for lang in language.LANGUAGES:
                text = (folder / FOLDER / f"{page}.{lang}.md").read_text("utf-8")
                for title, url in bulletin.LINK.findall(text):
                    to, _hash, at = url.partition(".html#")
                    if not url.startswith("https://") and at not in known.get(to, ()):
                        wrong.append(f"{page}.{lang}.md: this link leads nowhere: {title}")
                wrong += [f"{page}.{lang}.md: there is no picture {f}" for f in re.findall(r"(?m)^\{(?:picture|tlp): ([^;{}]+);", text) if not (folder / FOLDER / "img" / f).is_file()]
    if wrong:
        raise SystemExit("content/book has mistakes:\n" + "\n".join(f"  {w}" for w in wrong))
    return pages


def size(path):
    """' width=".." height=".."' of a WebP picture, so that the page doesn't jump while it loads."""
    head = path.read_bytes()[:30]
    if head[12:16] == b"VP8 ":
        w, h = (x & 0x3FFF for x in struct.unpack("<HH", head[26:30]))
    elif head[12:16] == b"VP8X":
        w, h = (int.from_bytes(head[k:k + 3], "little") + 1 for k in (24, 27))
    else:
        return ""
    return f' width="{w}" height="{h}"'
