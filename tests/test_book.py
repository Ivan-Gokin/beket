"""The method as a book: its texts in content/book/, the chapters made from them, and the old addresses that lead there."""
import json
import re

import pytest
import yaml

from cti import book, content, language, method, site, topics
from test_landscape import store  # noqa: F401
from test_method import approve, build, folder  # noqa: F401
from test_site import NOW


def test_the_chapters_follow_the_cycle(store, folder):  # noqa: F811
    approve(folder)
    files = build(store, folder)
    phases = yaml.safe_load((folder / "method.yaml").read_text("utf-8"))["cycle"]["phases"]
    order = ["book", "foreword", *(p["key"] for p in phases), "appendix"]
    first = files["en/book.html"]
    assert [p["key"] for p in phases] == ["planning", "collecting", "processing", "analysis", "release", "feedback"]
    assert re.findall(r'<li class="c-(\w+)"', first) == order[2:-1]
    for n, page in enumerate(order):
        text = files[f"en/{page}.html"]
        tabs = re.findall(r'href="(\w+)\.html"', text.partition('<nav class="tabs"')[2].partition("</nav>")[0])
        assert tabs == order and text.count("<h1>") == 1 and "{" not in re.sub(r"<[^>]+>", "", text.partition("<main")[2].partition("</main>")[0])
        turn = dict(re.findall(r'<a class="(\w+)" href="(\w+)\.html"', text.partition('turn-page"')[2].partition("</nav>")[0]))
        assert turn == {**({"prev": order[n - 1]} if n else {}), **({"next": order[n + 1]} if n + 1 < len(order) else {}), **({"again": "planning"} if page == "feedback" else {})}
        assert ("Chapter " in text.partition("<main")[2]) == (page in order[2:-1])
    assert "2.1" not in first and "--n:\"2.\"" in files["collecting.html"]


def test_old_addresses_lead_into_the_book(store, folder, tmp_path):  # noqa: F811
    approve(folder)
    files = build(store, folder)
    want = {"pipeline": "book.html", "requirements": "planning.html#requirements", "products": "planning.html#products", "collection": "collecting.html#collection", "sources": "collecting.html#sources", "scales": "analysis.html#scales"}
    ids = lambda name: set(re.findall(r'\bid="?([\w-]+)', files[name]))
    for old, new in want.items():
        for up in ("", "en/"):
            page = files[f"{up}{old}.html"]
            assert f'url={new}"></noscript>' in page and f'data-to="{new}"' in page and "noindex" in page
            inside = json.loads(site.html.unescape(re.search(r'data-parts="([^"]*)"', page)[1]))
            for to in (new, *inside.values()):
                name, _hash, at = to.partition("#")
                assert up + name in files and (not at or at in ids(up + name)), to
            if old == "pipeline":
                assert inside["release"] == "release.html" and len(inside) == 6
            if old in ("products", "scales"):
                assert inside["follow"] == "planning.html#follow" and inside["tlp"] == "release.html#tlp"
    assert all(f'"{old}.html' not in text for name, text in files.items() if name.endswith(".html") and name.rpartition("/")[2][:-5] not in want for old in want)        # nothing on the site needs them


def test_the_pictures_go_with_the_book(store, folder, tmp_path):  # noqa: F811
    make = lambda: site.Site(store, topics.load(store, folder), NOW, folder=folder).write(tmp_path / "out")
    approve(folder, "products")
    make()
    assert not (tmp_path / "out" / "book").exists()
    approve(folder)
    make()
    page = (tmp_path / "out" / "en" / "release.html").read_text("utf-8")
    for src, w, h in re.findall(r'<img src="\.\./(book/[^"]+)" alt="[^"]+" width="(\d+)" height="(\d+)"', page):
        assert (tmp_path / "out" / src).is_file() and int(w) > 500 and int(h) > 500
    assert page.count('<img src="../book/') == 2


def test_the_shapes():
    page = book.parse("""# T

Lead.

## A {#a: Short}

> Said.
> - [Who](https://who.test/)

{bars}
| Use | Share |
| --- | --- |
| Hunting | 51% |

Text.

{steps}

## B {#b}

{rows}
- **Person:** reads
""")
    assert page.lead == "Lead." and [(s.id, s.title, s.short) for s in page.sections] == [("a", "A", "Short"), ("steps", "", ""), ("b", "B", "")]
    assert page.sections[0].items == [("quote", "Said.", "[Who](https://who.test/)"), ("bars", [["Hunting", "51%"]]), ("p", "Text.")]


@pytest.mark.parametrize("text, why", [
    ("no title", "title"), ("# T\n\n## A", "address"), ("# T\n\n{magic}", "don't know"), ("# T\n\n{bars}\n\ntext", "two columns"), ("# T\n\n{rows}\n- plain", "in bold"),
    ("# T\n\n{steps}\n\ntext", "heading of its own"), ("# T\n\nsome {steps} here", "line of their own"), ("# T\n\n{picture: a.webp}", "don't know"),
])
def test_a_mistake_in_a_page_is_explained(text, why):
    with pytest.raises(ValueError, match=why):
        book.parse(text)


@pytest.mark.parametrize("name, change, why", [
    ("planning.uk.md", None, "planning.uk.md is missing"),
    ("planning.uk.md", lambda t: t.replace("{steps}\n", ""), "planning: the languages differ"),
    ("release.en.md", lambda t: t.replace("planning.html#follow", "planning.html#nothing"), "leads nowhere"),
    ("release.en.md", lambda t: t.replace("rider.webp", "nobody.webp"), "no picture nobody.webp"),
    ("processing.uk.md", lambda t: t.replace("{#pain", "{#why"), "stands there twice"),
])
def test_mistakes_in_the_book_stop_the_build(folder, name, change, why):  # noqa: F811
    path = folder / "book" / name
    text = path.read_text("utf-8")
    path.unlink()
    if change:
        path.write_text(change(text), "utf-8")
    data = method.load(folder)
    with pytest.raises(SystemExit, match=why):
        book.load(folder, [p["key"] for p in data["cycle"]["phases"]], {"hacked": "follow"})


def test_the_text_is_ours_and_clean():
    for path in (content.CONTENT / "book").glob("*.md"):
        text = path.read_text("utf-8")
        assert not re.search("[\u2013\u2014]", text) and (path.name.split(".")[1] == "uk" or not re.search("[\u0400-\u04ff]", text)), path.name
    assert {p.name.split(".")[1] for p in (content.CONTENT / "book").glob("*.md")} == set(language.LANGUAGES)
