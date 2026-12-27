from datetime import datetime, timedelta, timezone

import httpx
import pytest
import yaml

from cti import __main__ as cli
from cti import sources as catalog
from cti.fetch import make_client

NOW = datetime(2026, 12, 24, 5, 17, tzinfo=timezone.utc)
SHARED = [
    {"id": "epss", "kind": "epss", "url": "https://epss.test/e", "grade": "A"},
    {"id": "blog", "kind": "rss", "section": "research", "article": "none", "hosts": ["blog.test"],
     "url": "https://blog.test/feed", "grade": "F", "max_quiet": 30},
]
LONG = "The malware contacts evil-c2[.]com and exploits CVE-2026-1111. " + "More detail about the ransomware. " * 60


def post(n, days, host="new.test", text="A phishing campaign", title=None):
    when = (NOW - timedelta(days=days)).strftime("%a, %d %b %Y %H:%M:%S GMT")
    return (f"<item><title>{title or f'Malware report {n}'}</title><link>https://{host}/p/{n}</link>"
            f"<pubDate>{when}</pubDate><description>{text}</description></item>")


def rss(*posts):
    return f'<rss version="2.0"><channel><title>x</title>{"".join(posts)}</channel></rss>'


def look(pages, url="https://new.test/feed", existing=SHARED, **kw):
    def answer(request):
        page = pages.get(str(request.url), 404)
        if isinstance(page, httpx.Response):
            return page
        return httpx.Response(page) if isinstance(page, int) else httpx.Response(200, text=page)
    with make_client(httpx.MockTransport(answer)) as client:
        entry, results = catalog.inspect(client, url, existing, why=kw.pop("why", "good reports"), now=NOW, sleep=lambda s: None, **kw)
    return entry, {level: " | ".join(t for lv, t in results if lv == level) for level in ("stop", "warn", "ok")}


WEEKLY = [post(n, 7 * n + 1, text=LONG) for n in range(12)]


def test_good_feed_is_described_correctly():
    entry, r = look({"https://new.test/feed": rss(*WEEKLY)}, why="  weekly \n reports ")
    assert r["stop"] == r["warn"] == ""
    assert entry == {"id": "new", "kind": "rss", "section": "research", "article": "feed", "hosts": ["new.test"], "grade": "F",
                     "max_quiet": 21, "checked": NOW.date(), "why": "weekly reports", "url": "https://new.test/feed"}
    assert "1 CVEs" in r["ok"] and "1 IOCs" in r["ok"]


def test_feed_is_found_from_a_normal_page():
    page = ('<html><link rel="alternate" type="application/rss+xml" title="Comments Feed" href="/comments/feed">'
            '<link rel="alternate" type="application/rss+xml" href="/feed"></html>')
    entry, _ = look({"https://new.test/blog": page, "https://new.test/feed": rss(*WEEKLY)}, "https://new.test/blog")
    assert entry["url"] == "https://new.test/feed"


def test_short_feed_with_full_pages_is_read_by_page():
    pages = {"https://new.test/feed": rss(*[post(n, 7 * n + 1) for n in range(5)]),
             "https://new.test/p/0": f"<html><article><p>{LONG}</p></article></html>"}
    assert look(pages)[0]["article"] == "page"
    entry, r = look({"https://new.test/feed": pages["https://new.test/feed"]})
    assert entry["article"] == "none" and "expect few IOCs" in r["warn"]


@pytest.mark.parametrize("url", ["http://new.test/feed", "https://127.0.0.1/feed", "https://[::1]/feed", "https://localhost/feed",
                                 "https://u:p@new.test/feed", "https://new.test:8443/feed", "https://new.test/feed?api_key=abc",
                                 "https://db.internal/feed", "file:///etc/passwd", "https://new.test:x/"])
def test_unsafe_addresses_are_refused_without_a_request(url):
    entry, r = look({}, url)
    assert entry is None and "address" in r["stop"].lower() and "HTTP" not in r["stop"]


def test_page_cannot_point_to_an_unsafe_feed():
    page = '<html><link type="application/rss+xml" href="https://169.254.169.254/feed"></html>'
    entry, r = look({"https://new.test/": page}, "https://new.test/")
    assert entry is None and "not an IP address" in r["stop"]


@pytest.mark.parametrize("body, reason", [
    (403, "HTTP 403"),
    ("<html>hello</html>", "isn't a feed"),
    (rss(post(1, 1), post(2, 2)), "Only 2 items"),
    (rss(*[post(n, 400 + n) for n in range(5)]), "abandoned"),
    (rss(*[f"<item><title>t</title><link>https://new.test/{n}</link></item>" for n in range(5)]), "usable date"),
])
def test_bad_feeds_are_refused(body, reason):
    entry, r = look({"https://new.test/feed": body})
    assert entry is None and reason in r["stop"]


def test_a_reason_is_required():
    assert look({"https://new.test/feed": rss(*WEEKLY)}, why=" ")[0] is None


def test_duplicates_are_refused():
    assert "Already on the list as blog" in look({"https://www.blog.test/feed/": rss(*WEEKLY)}, "https://www.blog.test/feed/")[1]["stop"]
    same = rss(*[post(n, n, "blog.test") for n in range(6)])
    entry, r = look({"https://mirror.test/feed": same, "https://blog.test/feed": same}, "https://mirror.test/feed")
    assert entry is None and "100% of its items already come from blog" in r["stop"]


def test_warnings_for_off_topic_stale_noisy_and_collected_feeds():
    dull = [post(n, 100 + n, text="Cake recipe " * 200, title="Cakes") for n in range(6)]
    entry, r = look({"https://new.test/feed": rss(*dull)})
    assert entry and "Newest item: 15 September 2026" in r["warn"] and "0% of the newest" in r["warn"]
    many = [post(n, n / 48, f"site{n}.test", LONG) for n in range(60)]
    r = look({"https://new.test/feed": rss(*many)})[1]
    assert "items a day" in r["warn"] and "different sites" in r["warn"]


def test_ids_do_not_clash():
    existing = SHARED + [{**SHARED[1], "id": "new", "url": "https://other.test/feed", "hosts": ["other.test"]}]
    assert look({"https://new.test/feed": rss(*WEEKLY)}, existing=existing)[0]["id"] == "new_2"
    assert "is taken" in look({"https://new.test/feed": rss(*WEEKLY)}, existing=existing, sid="new")[1]["stop"]


# ---------- the two files ----------

MINE = {"id": "own", "kind": "rss", "section": "news", "article": "none", "hosts": ["own.test"], "url": "https://own.test/feed",
        "grade": "F", "max_quiet": 30, "checked": NOW.date(), "why": "mine"}


def test_yours_wins_over_the_shared_list():
    assert [s["id"] for s in catalog.merge(SHARED, [MINE, {"id": "blog", "enabled": False}])] == ["epss", "own"]
    assert catalog.merge(SHARED, [{"id": "blog", "grade": "B"}])[1]["grade"] == "B"
    # An update brings the source you already added, under the same id or another one.
    for twin in ({**MINE, "url": "https://own.test/other"}, {**MINE, "id": "their_name"}):
        got = [s for s in catalog.merge(SHARED + [twin], [MINE]) if "own.test" in s["url"]]
        assert got == [MINE]
    # An update drops a source you had changed.
    assert catalog.validate(SHARED, [{"id": "gone", "enabled": False}]) == []


@pytest.mark.parametrize("change, message", [
    ({"checked": None}, "not checked yet"), ({"why": ""}, "say in"), ({"grade": "Z"}, "grade"), ({"section": "kev"}, "section"),
    ({"url": "http://own.test/feed"}, "https"), ({"hosts": "own.test"}, "hosts"), ({"hosts": ["https://own.test"]}, "hosts"),
    ({"max_quiet": "30"}, "max_quiet"), ({"articel": "page"}, "unknown field"), ({"id": "Own Blog"}, "id must"), ({"id": "a" * 31}, "id must"),
])
def test_mistakes_in_the_file_are_explained(change, message):
    problems = catalog.validate(SHARED, [{**MINE, **change}])
    assert len(problems) == 1 and message in problems[0]


def test_same_source_twice_and_unchangeable_fields():
    assert len(catalog.validate(SHARED, [MINE, MINE])) == 2
    assert "can't be changed" in catalog.validate(SHARED, [{"id": "blog", "hosts": ["evil.test"]}])[0]


@pytest.fixture
def folder(tmp_path, monkeypatch):
    (tmp_path / "sources.yaml").write_text(yaml.safe_dump(SHARED))
    (tmp_path / "ignore_hosts.txt").write_text("github.com\n")
    (tmp_path / "my_ignore_hosts.txt").write_text("# note\nMine.test\n")
    (tmp_path / "my_sources.yaml").write_text("# my comment\n")
    return tmp_path


def test_append_keeps_the_file_and_adds_a_loadable_entry(folder):
    catalog.append(MINE, folder)
    catalog.append({**MINE, "id": "second", "url": "https://own.test/2", "why": "лише: \"новини\" # так"}, folder)
    assert (folder / "my_sources.yaml").read_text("utf-8").startswith("# my comment\n")
    sources, ignore = catalog.load_config(folder)
    assert [s["id"] for s in sources] == ["epss", "blog", "own", "second"] and sources[3]["why"] == "лише: \"новини\" # так"
    assert ignore == {"github.com", "mine.test"}
    with pytest.raises(SystemExit):
        catalog.append(MINE, folder)
    assert len(catalog.load_config(folder)[0]) == 4


def test_broken_file_stops_with_a_message(folder):
    (folder / "my_sources.yaml").write_text("- {id: own, url: 'https://own.test/feed'}\n")
    with pytest.raises(SystemExit, match="missing"):
        catalog.load_config(folder)
    (folder / "my_sources.yaml").write_text("- {id: [\n")
    with pytest.raises(SystemExit, match="not valid YAML"):
        catalog.load_config(folder)


def test_command_adds_only_after_warnings_are_accepted(folder, monkeypatch, capsys):
    monkeypatch.setattr(catalog, "CONTENT", folder)
    monkeypatch.setattr(cli, "load_config", lambda: catalog.load_config(folder))
    monkeypatch.setattr(catalog.append, "__defaults__", (folder,))
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(folder / "summary.md"))
    for level, code in (("warn", 1), ("ok", 0)):
        monkeypatch.setattr(catalog, "inspect", lambda *a, **k: (MINE, [(level, "a | b")]))
        if code:
            with pytest.raises(SystemExit, match="warnings"):
                cli.main(["add-source", "https://own.test/feed", "--why", "x"])
            assert "own" not in (folder / "my_sources.yaml").read_text()
        else:
            cli.main(["add-source", "https://own.test/feed", "--why", "x", "--dry-run"])
            assert "own.test" not in (folder / "my_sources.yaml").read_text()
            cli.main(["add-source", "https://own.test/feed", "--why", "x"])
    assert catalog.load_config(folder)[0][-1]["id"] == "own"
    assert r"a \| b" in (folder / "summary.md").read_text()


def test_the_brief_is_shown_on_github(tmp_path, monkeypatch):
    from cti.store import LocalStore
    store = LocalStore(tmp_path / "data")
    for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary.md"))
    monkeypatch.setattr(cli.brief, "build", lambda *a: {"title": "Brief", "sections": [("News", "", [("", [("Headline", None)])])]})
    cli.publish_brief(store, None, [], "20261224T051702Z")
    assert "Headline" in (tmp_path / "summary.md").read_text() and b"Headline" in store.get("README.md")
    assert b"Headline" in store.get("brief/20261224T051702Z.uk.md")
