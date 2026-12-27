from datetime import datetime, timedelta, timezone

import httpx
import pytest

from cti import parse, pipeline, sources
from test_run import everything
from cti.fetch import make_client
from cti.store import LocalStore

NOW = datetime(2026, 12, 24, 5, 17, tzinfo=timezone.utc)
BASE = "https://www.lab.test/us/blog/threat-insight"
SRC = {"id": "lab", "kind": "page", "only": "/blog/threat-insight/", "section": "research", "article": "page", "hosts": ["lab.test"],
       "url": BASE, "grade": "F", "max_quiet": 90}
LONG = "The malware contacts evil-c2[.]com and exploits CVE-2026-1111. " + "More detail about the ransomware. " * 60


def card(slug, title, date, folder="threat-insight"):
    """The whole card is one link, as on Proofpoint and ExaTrack."""
    return (f'<div class="card"><a href="/us/blog/{folder}/{slug}"><img alt="x"><span>Threat Insight</span><div><time>{date}</time>'
            f"<span>By the team</span><h3>{title}</h3></div></a></div>")


def listing(*cards):
    return ('<html><body><nav><a href="/us/blog/threat-insight/from-the-menu">Menu</a></nav><main><a href="/us/blog">Blog</a>'
            f'<h1>Threat Insight</h1>{"".join(cards)}<a href="/us/blog/threat-insight?page=2">Load more</a>'
            '<a href="https://other.test/blog/threat-insight/x">Other</a></main><footer><a href="/us/blog/threat-insight/old">Old</a></footer></body></html>')


def titles(html, only="/blog/threat-insight/"):
    return {i["title"]: i["published_at"] and f"{i['published_at']:%Y-%m-%d}" for i in parse.parse_page(html.encode(), BASE, only)}


def test_cards_that_are_one_link():
    got = titles(listing(card("a", "Killing 2026: The Year", "December 16, 2026"), card("b", "UAC report", "26 novembre 2026"),
                         card("a", "Killing 2026: The Year", "December 16, 2026"), card("n", "Product", "September 3, 2026", "corporate-news")))
    assert got == {"Killing 2026: The Year": "2026-12-16", "UAC report": "2026-11-26"}


def test_cards_with_separate_title_and_button():
    one = ('<li><p>10 грудня 2026</p><h2><a href="/us/blog/threat-insight/{0}">Звіт {0}</a></h2><p>Опис</p>'
           '<a href="/us/blog/threat-insight/{0}?utm_source=x">Read more</a></li>')
    plain = '<div><a href="/us/blog/threat-insight/c">Read more</a><h3>Third as of 1 May 2020</h3></div>'
    assert titles(listing("<ul>", one.format(1), one.format(2), "</ul>", plain)) == {"Звіт 1": "2026-12-10", "Звіт 2": "2026-12-10", "Third as of 1 May 2020": None}


@pytest.mark.parametrize("text, expected", [
    ("Dec 16, 2026", "2026-12-16"), ("16 Dec. 2026", "2026-12-16"), ("1er août 2026", "2026-08-01"), ("6 août 2026", "2026-08-06"),
    ("9 juin 2026", "2026-06-09"), ("28 juillet 2026", "2026-07-28"), ("5 листопада 2026", "2026-11-05"), ("3 липня 2026", "2026-07-03"),
    ("15 травня 2026 року", "2026-05-15"), ("21.12.2026 09:00", "2026-12-21"), ("2026-12-01", "2026-12-01"), ("May 4th, 2026", "2026-05-04"),
    ("01/02/2026", None), ("31 February 2026", None), ("version 12 build 2026", None), ("99.99.2026", None), ("", None)])
def test_dates_as_people_write_them(text, expected):
    got = parse.text_date(text)
    assert (got and f"{got:%Y-%m-%d}") == expected


# ---------- in the pipeline ----------

def go(store, pages, now):
    waits = []
    def answer(request):
        body = pages.get(str(request.url))
        return httpx.Response(200, text=body) if body else httpx.Response(404)
    with make_client(httpx.MockTransport(answer)) as client:
        run_id, failures = pipeline.run(store, client, [SRC], frozenset(), now=now, sleep=waits.append)
    text = everything(store, [SRC], run_id)
    return run_id, failures, text, waits


def undated(*slugs):
    return listing(*[card(s, f"Report {s}", "") for s in slugs])


def test_undated_page_lists_only_later_additions(tmp_path):
    store = LocalStore(tmp_path)
    first, _, text, _ = go(store, {BASE: undated("a", "b", "c")}, NOW)
    assert "Report" not in text
    article = f'<html><head><meta property="article:published_time" content="2026-12-24T09:00:00Z"></head><article>{LONG}</article></html>'
    second, _, text, waits = go(store, {BASE: undated("d", "a", "b"), BASE + "/d": article}, NOW + timedelta(hours=10))
    assert "Report d (lab) · CVE-2026-1111 · 1 IOC" in text and "Report a" not in text
    assert 10 in waits
    row = [i for i in pipeline.read_tables(store, "items") if i["title"] == "Report d"][0]
    assert row["published_at"] == datetime(2026, 12, 24, 9, tzinfo=timezone.utc)
    for run_id in (first, second):          # a replay gives the same tables
        keys = [f"{t}/year=2026/month=12/{run_id}.parquet" for t in ("items", "iocs")]
        before = [store.get(k) for k in keys]
        pipeline.replay(store, [SRC], frozenset(), run_id)
        assert [store.get(k) for k in keys] == before


def test_redesign_does_not_flood_and_a_broken_page_is_reported(tmp_path):
    store = LocalStore(tmp_path)
    go(store, {BASE: undated("a", "b", "c")}, NOW)
    _, failures, text, _ = go(store, {BASE: undated("new-a", "new-b", "new-c")}, NOW + timedelta(hours=10))
    assert failures == {} and "Report" not in text
    _, failures, _, _ = go(store, {BASE: "<html><body>Loading...</body></html>"}, NOW + timedelta(hours=20))
    assert "may have changed" in failures["lab"]


def test_dated_page_works_from_the_first_run(tmp_path):
    page = listing(card("a", "Fresh", "December 23, 2026"), card("b", "Old", "October 1, 2026"))
    _, _, text, _ = go(LocalStore(tmp_path), {BASE: page, BASE + "/a": f"<article>{LONG}</article>"}, NOW)
    assert "Fresh (lab) · CVE-2026-1111" in text and "Old" not in text


# ---------- adding ----------

def add(pages, url=BASE, **kw):
    def answer(request):
        body = pages.get(str(request.url))
        return httpx.Response(200, text=body) if body else httpx.Response(404)
    with make_client(httpx.MockTransport(answer)) as client:
        entry, results = sources.inspect(client, url, [], why="x", now=NOW, sleep=lambda s: None, **kw)
    return entry, " | ".join(t for _, t in results)


CARDS = [card(s, f"Malware report {s}", f"December {n}, 2026") for n, s in ((20, "a"), (10, "b"), (1, "c"))]


def test_page_without_a_feed():
    pages = {BASE: listing(*CARDS), BASE + "/a": f"<article>{LONG}</article>"}
    entry, said = add(pages)
    assert entry is None and "run again with --only /us/blog/threat-insight/" in said
    entry, said = add(pages, only="/blog/threat-insight/")
    assert (entry["kind"], entry["only"], entry["article"], entry["url"]) == ("page", "/blog/threat-insight/", "page", BASE)
    assert sources.validate([], [entry]) == [] and "Newest item: 20 December 2026" in said
    entry, said = add({**pages, "https://www.lab.test/robots.txt": "User-agent: *\nDisallow: /us/blog/\n"}, only="/blog/threat-insight/")
    assert entry is None and "robots.txt" in said


def test_undated_page_can_be_added():
    entry, said = add({BASE: listing(*[card(s, f"Malware {s}", "") for s in "abc"])}, only="/blog/threat-insight/")
    assert entry["max_quiet"] == 90 and "3 have no date" in said


@pytest.mark.parametrize("link", ['<a href="rss.xml">RSS</a>', '<a href="/feed/"><svg></svg></a>', '<a href="/rss.xml">Subscribe</a>'])
def test_feed_linked_only_in_the_footer_is_found(link):
    """ExaTrack does this, and the first version of the check missed it."""
    feed = '<rss version="2.0"><channel><title>x</title>' + "".join(
        f"<item><title>Malware {n}</title><link>https://lab.test/p/{n}</link><pubDate>{(NOW - timedelta(days=n)):%a, %d %b %Y} 00:00:00 +0000</pubDate></item>"
        for n in range(5)) + "</channel></rss>"
    page = f"<html><body><main>x</main><footer><a href='https://news.test/feed'>RSS</a>{link}</footer></body></html>"
    entry, _ = add({"https://lab.test/publications.html": page, "https://lab.test/rss.xml": feed, "https://lab.test/feed/": feed},
                   "https://lab.test/publications.html")
    assert entry["kind"] == "rss" and entry["url"] in ("https://lab.test/rss.xml", "https://lab.test/feed/")


def test_page_needs_a_path():
    assert "missing only" in sources.validate([{k: v for k, v in SRC.items() if k != "only"}], [])[0]
