import json
import re
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
import pytest

from cti import __main__ as cli
from cti import brief, cleanup, girs, pipeline
from cti.fetch import FetchError, make_client
from cti.store import LocalStore, open_store

NOW = datetime(2026, 12, 24, 5, 17, tzinfo=timezone.utc)
SOURCES = [
    {"id": "kev", "kind": "kev", "url": "https://kev.test/k.json", "grade": "A", "max_quiet": 14},
    {"id": "epss", "kind": "epss", "url": "https://epss.test/e", "grade": "A"},
    {"id": "blog", "kind": "rss", "section": "research", "article": "page", "hosts": ["blog.test"],
     "url": "https://blog.test/feed", "grade": "F", "max_quiet": 30},
    {"id": "news", "kind": "rss", "section": "news", "article": "none", "hosts": ["news.test"],
     "url": "https://news.test/feed", "grade": "F", "max_quiet": 7},
]
ARTICLE = "<html><article><p>Exploits CVE-2026-1111. C2 evil-c2[.]com, 45.77.12[.]9, main.py</p></article></html>"


def day(n):
    return (NOW - timedelta(days=n)).strftime("%a, %d %b %Y %H:%M:%S GMT")


def feed(*items):
    body = "".join(f"<item><title>{t}</title><link>{u}</link><pubDate>{d}</pubDate><description>{s}</description></item>"
                   for t, u, d, s in items)
    return f'<rss version="2.0"><channel><title>x</title>{body}</channel></rss>'


def kev(*rows):
    return json.dumps({"vulnerabilities": [{"cveID": c, "vendorProject": "Acme", "product": "VPN", "vulnerabilityName": "Acme VPN RCE Vulnerability",
                                            "dateAdded": a, "dueDate": d} for c, a, d in rows]})


class Web:
    """A fake internet. pages: url -> body, status code, or (body, etag)."""

    def __init__(self):
        self.asked = []
        self.pages = {
            "https://kev.test/k.json": kev(("CVE-2026-1111", "2026-12-23", "2026-12-26"), ("CVE-2020-0001", "2021-01-01", "2021-02-01")),
            "https://blog.test/feed": feed(("New attack", "https://blog.test/new", day(1), "short"),
                                           ("Old post", "https://blog.test/old", day(300), "old[.]com")),
            "https://blog.test/new": ARTICLE,
            "https://news.test/feed": feed(("Headline [x](http://bad)", "https://news.test/1", day(1), "text")),
        }

    def __call__(self, request):
        url = str(request.url)
        self.asked.append(url)
        if url.startswith("https://epss.test/"):
            return httpx.Response(200, json={"data": [{"cve": c, "epss": "0.94"} for c in request.url.params["cve"].split(",")]})
        page = self.pages.get(url, 404)
        if isinstance(page, int):
            return httpx.Response(page)
        if isinstance(page, httpx.Response):
            return page
        if isinstance(page, tuple):
            if request.headers.get("if-none-match") == page[1]:
                return httpx.Response(304)
            return httpx.Response(200, text=page[0], headers={"etag": page[1]})
        return httpx.Response(200, text=page)


@pytest.fixture
def web():
    return Web()


@pytest.fixture
def store(tmp_path):
    return LocalStore(tmp_path)


def go(store, web, now=NOW):
    with make_client(httpx.MockTransport(web)) as client:
        return pipeline.run(store, client, SOURCES, frozenset(), now=now, sleep=lambda s: None)


def items(store, after=""):
    return {i["item_id"] if i["section"] == "kev" else i["title"]: i for i in pipeline.read_tables(store, "items", after)}


def everything(store, sources, run_id, lang="en"):
    """The brief and the list of things to check, as one text."""
    state, needs = pipeline.load_state(store), girs.Requirements()
    return brief.to_text(brief.build(store, state, run_id, needs, lang)) + brief.to_text(check=brief.to_check(store, state, sources, run_id, needs))


def listing(store, run_id):
    return everything(store, SOURCES, run_id)


def test_first_run(store, web):
    run_id, failures = go(store, web)
    assert failures == {}
    got = items(store)
    new = got["New attack"]
    assert new["text_from"] == "article" and new["kev_cves"] == ["CVE-2026-1111"] and new["epss_max"] == 0.94
    assert new["ioc_count"] == 2
    assert got["Old post"]["text_from"] == "not analysed" and "https://blog.test/old" not in web.asked
    status = {i["value"]: i["status"] for i in pipeline.read_tables(store, "iocs")}
    assert status == {"evil-c2.com": "ioc", "45.77.12.9": "review", "main.py": "mention"}


def test_weekly_brief(store, web):
    web.pages["https://blog.test/feed"] = feed(("New attack on VPNs", "https://blog.test/new", day(1), "short"), ("Old post", "https://blog.test/old", day(300), "old[.]com"),
                                               ("Worm in npm packages", "https://blog.test/npm", day(2), "A supply chain attack"))
    run_id, _ = go(store, web)
    text = listing(store, run_id)
    assert "CVE-2026-1111 Acme VPN RCE · 3-day deadline (2026-12-26) · EPSS 94%" in text
    assert "New attack on VPNs (blog) · exploited: CVE-2026-1111 · 2 IOC" in text
    assert "45[.]77[.]12[.]9" in text and "45.77.12.9" not in text
    assert "Old post" not in text and "CVE-2020-0001" not in text and "main.py" not in text
    first, second, third, rest = re.split(r"GIR-\d: ", text)[1:4] + [text.split("WHAT THIS BRIEF CAN'T ANSWER")[1]]
    assert "Nothing in this week's reports." in first and "Acme VPN RCE" in third and "Worm in npm packages" in second.split("EEI-2.1")[1]
    assert text.count("Worm in npm packages") == 1 and "This needs an analyst." in rest and "Headline" not in text       # a news site is not an original
    uk = everything(store, SOURCES, run_id, "uk")
    assert "Тижневий огляд, 17.12.2026 - 24.12.2026" in uk and "строк 3 дн. (2026-12-26)" in uk and "Worm in npm packages" in uk


def test_a_title_cannot_inject_a_link():
    content = {"title": "t", "sections": [("h", "", [("", [("Headline [x](http://bad)", "https://news.test/a b)")])])]}
    assert r"Headline \[x\](http://bad) [open](https://news.test/a%20b%29)" in brief.to_markdown(content)


def test_one_brief_a_week():
    at = lambda d, h=5: datetime(2026, 12, d, h, tzinfo=timezone.utc)
    sent = lambda d, h=5: {"last_brief": f"{at(d, h):%Y%m%dT%H%M%SZ}"}
    due = lambda last, now: brief.due(last, now, (0, time(6), timezone.utc))
    assert due({}, at(24)) and due(sent(24), at(28, 6)) and due(sent(20), at(23))       # 28 and 21 December are Mondays
    assert not due(sent(24), at(27, 23)) and not due(sent(24), at(28, 5)) and not due(sent(28, 6), at(28, 17)) and not due(sent(28, 6), at(31))


def test_thursday_at_two_in_summer_and_in_winter():
    """The schedule has a run for each. Only the right one may write the brief."""
    cadence = (3, time(14), ZoneInfo("Europe/Paris"))
    utc = lambda *a: datetime(*a, tzinfo=timezone.utc)
    last = lambda d: {"last_brief": f"{d - timedelta(days=7):%Y%m%dT%H%M%SZ}"}
    winter, summer = utc(2026, 12, 31, 12, 41), utc(2027, 7, 1, 11, 41)
    assert brief.due(last(winter), winter, cadence) and not brief.due(last(winter), winter - timedelta(hours=1), cadence)
    assert brief.due(last(summer), summer, cadence) and brief.due(last(summer), summer + timedelta(hours=4), cadence)          # late, but not lost
    done = {"last_brief": f"{summer:%Y%m%dT%H%M%SZ}"}
    assert not brief.due(done, summer + timedelta(hours=1), cadence) and not brief.due(done, summer + timedelta(days=6, hours=23), cadence)


@pytest.mark.parametrize("text, want", [("", (0, time(6))), ('brief: {day: Thursday, time: "14:00"}', (3, time(14))), ("brief: {day: thursday, time: 14:00}", (3, time(14))),
                                        ("brief: {day: thu}", None), ('brief: {time: "25:00"}', None), ("brief: thursday", None), ("brief: {hour: 4}", None)])
def test_the_cadence_setting(tmp_path, text, want):
    (tmp_path / "my_settings.yaml").write_text(text)
    if want:
        assert cleanup.load_cadence(tmp_path)[:2] == want
    else:
        with pytest.raises(SystemExit, match="brief takes a day"):
            cleanup.load_cadence(tmp_path)


def test_a_brief_on_demand_leaves_the_weekly_one_alone(store, web):
    """It covers 7 days even if the last weekly one is older, and the next weekly one still starts where the last weekly one ended."""
    weekly = "20261217T114100Z"
    with make_client(httpx.MockTransport(web)) as client:
        run_id, _ = pipeline.run(store, client, SOURCES, frozenset(), now=NOW + timedelta(days=5), sleep=lambda s: None)
        pipeline.save_state(store, {**pipeline.load_state(store), "last_brief": weekly})
        cli.publish_brief(store, client, SOURCES, run_id, True)
        assert pipeline.load_state(store)["last_brief"] == weekly and store.get(f"brief/{run_id}.uk.md").decode().startswith("# Тижневий огляд, 22.12.2026 - 29.12.2026")
        cli.publish_brief(store, client, SOURCES, run_id)
        assert pipeline.load_state(store)["last_brief"] == run_id and store.get(f"brief/{run_id}.uk.md").decode().startswith("# Тижневий огляд, 17.12.2026 - 29.12.2026")


def test_second_run_adds_only_new_items(store, web):
    first, _ = go(store, web)
    web.pages["https://kev.test/k.json"] = kev(("CVE-2026-1111", "2026-12-23", "2026-12-26"), ("CVE-2026-2222", "2026-12-24", "2027-01-07"))
    go(store, web, NOW + timedelta(hours=10))
    assert set(items(store, after=first)) == {"kev:CVE-2026-2222"}


def test_unchanged_feed_is_not_downloaded_again(store, web):
    web.pages["https://news.test/feed"] = (web.pages["https://news.test/feed"], '"v1"')
    go(store, web)
    run_id, failures = go(store, web, NOW + timedelta(hours=10))
    assert failures == {} and store.get(f"raw/2026/12/24/{run_id}/news.feed.jsonl") is None


def test_broken_sources_do_not_stop_the_rest(store, web):
    web.pages["https://news.test/feed"] = 403
    web.pages["https://blog.test/feed"] = "<html>We moved</html>"
    for n in range(2):
        run_id, failures = go(store, web, NOW + timedelta(hours=n))
    assert failures == {"news": "HTTP 403", "blog": "could not read the response (ValueError)"}
    assert "kev:CVE-2026-1111" in items(store)
    text = listing(store, run_id)
    assert "news: failed 2 runs in a row, last error: HTTP 403" in text


def test_recovered_feed_still_reports_what_was_missed(store, web):
    page, web.pages["https://news.test/feed"] = web.pages["https://news.test/feed"], 500
    first, _ = go(store, web)
    web.pages["https://news.test/feed"] = page
    go(store, web, NOW + timedelta(hours=10))
    assert "Headline [x](http://bad)" in items(store, after=first)


def test_quiet_feed_is_flagged(store, web):
    web.pages["https://news.test/feed"] = feed(("a", "https://news.test/a", day(20), "t"))
    run_id, _ = go(store, web)
    assert "news: nothing new for 20 days (limit 7)" in listing(store, run_id)


@pytest.mark.parametrize("target", ["https://169.254.169.254/metadata", "http://blog.test/x", "https://blog.test.evil.com/"])
def test_article_links_cannot_leave_the_source(store, web, target):
    web.pages["https://blog.test/new"] = httpx.Response(302, headers={"location": target})
    go(store, web)
    assert target not in web.asked
    assert items(store)["New attack"]["text_from"] == "feed"


def test_oversized_response_is_refused(store, web, monkeypatch):
    monkeypatch.setattr("cti.fetch.MAX_BYTES", 1000)
    web.pages["https://news.test/feed"] = "x" * 5000
    assert go(store, web)[1]["news"].startswith("response is larger than")


def test_articles_over_the_cap_wait_for_the_next_run(store, web):
    many = [(f"P{n}", f"https://blog.test/{n}", day(1), "s") for n in range(14)]
    web.pages["https://blog.test/feed"] = (feed(*many), '"v1"')
    web.pages.update({f"https://blog.test/{n}": ARTICLE for n in range(14)})
    first, _ = go(store, web)
    assert sum(i["source_id"] == "blog" for i in items(store).values()) == 10
    go(store, web, NOW + timedelta(hours=10))
    assert len(items(store, after=first)) == 4


def test_replay_gives_the_same_tables_without_the_network(store, web):
    run_id, _ = go(store, web)
    go(store, web, NOW + timedelta(hours=10))
    keys = [f"{t}/year=2026/month=12/{run_id}.parquet" for t in ("items", "iocs")]
    before, asked = [store.get(k) for k in keys], len(web.asked)
    for k in keys:
        store.put(k, b"broken")
    pipeline.replay(store, SOURCES, frozenset(), run_id)
    assert [store.get(k) for k in keys] == before and len(web.asked) == asked


def test_raw_response_is_kept_exactly(store, web):
    body = b"\xff\xfe not text"
    web.pages["https://news.test/feed"] = httpx.Response(200, content=body)
    run_id, failures = go(store, web)
    assert "news" in failures
    assert pipeline._load_raw(store, "news", run_id, "feed")[0][1].body == body


def test_failed_telegram_repeats_items_next_time(store, web, monkeypatch, capsys):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "SECRET123")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    sent, up = [], [False]

    def telegram(request):
        if request.url.host != "api.telegram.org":
            return web(request)
        if not up[0]:
            raise httpx.ConnectError("down")
        sent.append(json.loads(request.content)["text"])
        return httpx.Response(200, json={"ok": True})

    with make_client(httpx.MockTransport(telegram)) as client:
        a, _ = pipeline.run(store, client, SOURCES, frozenset(), now=NOW, sleep=lambda s: None)
        with pytest.raises(FetchError) as err:
            cli.publish_brief(store, client, SOURCES, a)
        assert "SECRET123" not in str(err.value)
        up[0] = True
        b, _ = pipeline.run(store, client, SOURCES, frozenset(), now=NOW + timedelta(days=1), sleep=lambda s: None)
        cli.publish_brief(store, client, SOURCES, b)
        c, _ = pipeline.run(store, client, SOURCES, frozenset(), now=NOW + timedelta(days=8), sleep=lambda s: None)
        cli.publish_brief(store, client, SOURCES, c)
    assert "New attack" in sent[0] and "New attack" not in sent[1]


def test_long_message_is_split():
    sent = []
    transport = httpx.MockTransport(lambda r: sent.append(json.loads(r.content)["text"]) or httpx.Response(200))
    text = "".join(f"line {n} {'x' * 90}\n" for n in range(200))
    with make_client(transport) as client:
        brief.send_telegram(client, "t", "1", text)
    assert len(sent) > 1 and all(len(s) <= 4096 for s in sent) and "".join(sent) == text


def test_nothing_is_collected_into_a_folder_that_will_not_be_saved(tmp_path):
    env = {"GITHUB_ACTIONS": "true", "CTI_LOCAL_DIR": str(tmp_path)}
    with pytest.raises(SystemExit):
        open_store(env)
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "config").write_text("x")
    store = open_store(env)
    store.put("a/b", b"1")
    assert store.list("") == ["a/b"]


def test_real_config_is_complete():
    sources, ignore = cli.load_config()
    assert "github.com" in ignore
    for s in sources:
        assert s["url"].startswith("https://") and s["grade"] in "ABCDEF" and s["kind"] in ("rss", "page", "kev", "epss", "groups", "rules")
        if s["kind"] in ("rss", "page"):
            assert s["hosts"] and s["max_quiet"]
            assert (s["section"] in (*brief.SECTIONS, "news") and s["article"] != "post") or (s["section"], s["article"]) == ("social", "post")


@pytest.mark.parametrize("flags, last, published", [([], "", 0), (["--weekly"], "20261221T051700Z", 0), (["--weekly"], "20261216T051700Z", 1), (["--brief"], "20261221T051700Z", 1)])
def test_when_a_run_publishes(store, monkeypatch, flags, last, published):
    calls = []
    monkeypatch.setattr(cli, "open_store", lambda: store)
    monkeypatch.setattr(cli.pipeline, "run", lambda *a: ("20261224T051700Z", {}))
    monkeypatch.setattr(cli, "publish_brief", lambda *a: calls.append(a))
    monkeypatch.delenv("HEARTBEAT_URL", raising=False)
    pipeline.save_state(store, {**pipeline.load_state(store), "last_brief": last})
    cli.main(["run", *flags])
    assert len(calls) == published
    assert bool(store.get("landscape/techniques.csv")) != bool(published)          # without a brief the lists are rebuilt here, with one by publish_brief


def test_a_raw_file_never_outgrows_github(store, monkeypatch):
    from cti.fetch import Response
    monkeypatch.setattr(pipeline, "RAW_MOST", 700)
    pages = [(f"https://a.test/{n}", Response(200, b"x")) for n in range(9)]
    pipeline._save_raw(store, "blog", "20261224T051700Z", "articles", pages)
    kept = pipeline._load_raw(store, "blog", "20261224T051700Z", "articles")
    assert 0 < len(kept) < 9 and [u for u, _ in kept] == [u for u, _ in pages][:len(kept)] and len(store.get("raw/2026/12/24/20261224T051700Z/blog.articles.jsonl")) <= 700


def test_links_outlive_the_brief(store, web, monkeypatch):
    import csv
    import io
    for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "GITHUB_STEP_SUMMARY"):
        monkeypatch.delenv(name, raising=False)
    web.pages["https://blog.test/feed"] = feed(("=Worm, in \"npm\" packages", "https://blog.test/npm", day(1), "A supply chain attack"), ("Office party", "https://blog.test/party", day(1), "x"))
    links = lambda: list(csv.DictReader(io.StringIO(store.get(brief.LINKS).decode())))
    def publish(now):
        run_id, _ = go(store, web, now)
        with make_client(httpx.MockTransport(web)) as client:
            cli.publish_brief(store, client, SOURCES, run_id)
    publish(NOW)
    worm = [r for r in links() if r["url"] == "https://blog.test/npm"]
    assert worm == [{"brief": f"{NOW:%Y-%m-%d}", "requirement": "GIR-2", "published": worm[0]["published"], "source": "blog", "title": "'=Worm, in \"npm\" packages", "url": "https://blog.test/npm", "sectors": ""}]
    assert "https://blog.test/party" not in {r["url"] for r in links()}         # collected, but no brief mentioned it
    before = links()
    publish(NOW + timedelta(days=500))
    assert links()[:len(before)] == before and len({(r["brief"], r["url"]) for r in links()}) == len(links())
    assert len([k for k in store.list("brief/") if k.endswith(".uk.md")]) == 1 and store.list("items/year=2026") == []


def test_a_weekly_brief_keeps_its_links_after_one_on_demand(store, web):
    """The site shows a report only if an approved brief linked to it. A draft nobody approved must not claim it."""
    with make_client(httpx.MockTransport(web)) as client:
        for days, on_demand in ((0, True), (1, False)):
            run_id, _ = pipeline.run(store, client, SOURCES, frozenset(), now=NOW + timedelta(days=days), sleep=lambda s: None)
            cli.publish_brief(store, client, SOURCES, run_id, on_demand)
    rows = [line for line in store.get(brief.LINKS).decode().splitlines() if "https://blog.test/new" in line]
    assert [r[:10] for r in rows] == ["2026-12-24", "2026-12-25"]


def test_the_brief_leads_to_the_fix(store, web, monkeypatch):
    for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "GITHUB_STEP_SUMMARY"):
        monkeypatch.delenv(name, raising=False)
    data = json.loads(kev(("CVE-2026-1111", "2026-12-22", "2027-01-12"), ("CVE-2026-2222", "2026-12-23", "2026-12-26"), ("CVE-2026-3333", "2026-12-23", "2026-12-30")))
    late, soon, plain = data["vulnerabilities"]
    soon.update(notes="https://acme.test/notice-2222 ; ; BOD: https://www.cisa.gov/x ; https://nvd.nist.gov/vuln/detail/CVE-2026-2222", forensicTriage="Yes")
    late.update(notes="https://www.cisa.gov/x ; https://acme.test/notice-1111", forensicTriage="No")
    web.pages["https://kev.test/k.json"] = json.dumps(data)
    run_id, _ = go(store, web)
    with make_client(httpx.MockTransport(web)) as client:
        cli.publish_brief(store, client, SOURCES, run_id)
    text, uk = (store.get(f"brief/{run_id}.{part}.md").decode() for part in ("en", "uk"))
    assert text.index("CVE-2026-2222") < text.index("CVE-2026-3333") < text.index("CVE-2026-1111")        # the nearest date first
    lines = {c: next(x for x in text.splitlines() if c in x and "deadline" in x) for c in ("CVE-2026-1111", "CVE-2026-2222", "CVE-2026-3333")}
    assert "https://acme.test/notice-2222" in lines["CVE-2026-2222"] and "break-in" in lines["CVE-2026-2222"]
    assert "https://acme.test/notice-1111" in lines["CVE-2026-1111"] and "break-in" not in lines["CVE-2026-1111"]
    assert "cve.org" in lines["CVE-2026-3333"] and "шукати ознаки зламу" in uk


def test_old_numbers_change_once(store, web):
    web.pages["https://blog.test/feed"] = feed(("Worm in npm packages", "https://blog.test/npm", day(2), "A supply chain attack"))
    go(store, web)
    store.put(brief.LINKS, b"brief,requirement,published,source,title,url,sectors\n2026-12-24,GIR-2,2026-12-23,x,\"Flaw, a\",https://x.example/f,\n2026-12-24,GIR-1,2026-12-23,x,T,https://x.example/t,\n")
    now = lambda: {i["title"]: i["gir"] for i in pipeline.read_tables(store, "items")}
    before = now()
    assert before["Worm in npm packages"] == "GIR-2" and before["Acme VPN RCE"] == "GIR-3"
    state = pipeline.load_state(store)
    assert state.pop("numbers") == pipeline.NUMBERS             # as if stored by the old program
    pipeline.save_state(store, state)
    for _twice in range(2):
        pipeline.renumber(store, pipeline.load_state(store))
        after, links = now(), store.get(brief.LINKS).decode()
        assert after["Worm in npm packages"] == "GIR-3" and after["Acme VPN RCE"] == "GIR-2"
        assert "GIR-3,2026-12-23,x,\"Flaw, a\"" in links and "GIR-1,2026-12-23" in links
