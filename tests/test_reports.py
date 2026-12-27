import json
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

from cti import __main__ as cli
from test_run import everything
from cti import parse, pipeline, reports, sources
from cti.fetch import make_client
from cti.store import LocalStore

NOW = datetime(2026, 12, 24, 5, 17, tzinfo=timezone.utc)
VENDOR = {"id": "vendor", "kind": "rss", "section": "research", "article": "none", "hosts": ["vendor.test"],
          "url": "https://vendor.test/feed", "grade": "B", "max_quiet": 30}
OTHER = {**VENDOR, "id": "other", "hosts": ["other.test"], "url": "https://other.test/feed", "grade": "F"}
ANNA = {"id": "m_anna", "kind": "rss", "section": "social", "article": "post", "hosts": ["masto.test"], "grade": "F", "max_quiet": 30,
        "url": "https://masto.test/@anna.rss"}
BOB = {**ANNA, "id": "m_bob", "url": "https://masto.test/@bob.rss"}
LIST = [VENDOR, OTHER, ANNA, BOB]
FILLER = "The campaign used phishing and malware against several organisations. " * 20
BODY = f"<p>C2 evil-c2[.]com, CVE-2026-1111 and T1204.</p><p>{FILLER}</p>"
STAMP = '<meta property="article:published_time" content="2026-12-20T10:00:00+02:00"><meta property="og:title" content="Big report">'


def page(body=BODY, head=STAMP):
    return f"<html><head>{head}</head><body><nav><a href='https://other.test/ad'>ad</a></nav><article>{body}</article></body></html>"


def pdf(text):
    stream = b"BT /F1 12 Tf 10 700 Td 14 TL " + b"".join(b"(%s) Tj T* " % text[i:i + 90].encode() for i in range(0, len(text), 90)) + b"ET"
    objects = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
               b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 600 800]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
               b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream),
               b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>", b"<</Title(PDF report)/CreationDate(D:20261201120000Z)>>"]
    out, at = b"%PDF-1.4\n", []
    for n, o in enumerate(objects, 1):
        at.append(len(out))
        out += b"%d 0 obj%s endobj\n" % (n, o)
    xref = len(out)
    out += b"xref\n0 7\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % a for a in at)
    return out + b"trailer<</Size 7/Root 1 0 R/Info 6 0 R>>\nstartxref\n%d\n%%%%EOF" % xref


def toot(content):
    return json.dumps({"id": "1", "content": content, "url": "https://masto.test/@anna/110000000000000001", "created_at": "2026-12-22T08:00:00.000Z"})


POST = "https://masto.test/@anna/110000000000000001"
API = "https://masto.test/api/v1/statuses/110000000000000001"


class Web:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def __call__(self, request):
        url = str(request.url)
        self.asked.append(url)
        got = self.pages.get(url, 404)
        if isinstance(got, httpx.Response):
            return got
        return httpx.Response(got) if isinstance(got, int) else httpx.Response(200, content=got if isinstance(got, bytes) else got.encode())


def look(pages, url="https://vendor.test/r", seen=(), **kw):
    web = Web(pages)
    with make_client(httpx.MockTransport(web)) as client:
        record, results = reports.inspect(client, url, LIST, {"seen": {i: {} for i in seen}}, now=NOW, sleep=lambda s: None, **kw)
    said = {level: " | ".join(t for lv, t in results if lv == level) for level in ("stop", "warn", "ok")}
    return record, said, web


def test_vendor_page():
    record, said, _ = look({"https://vendor.test/r": page()}, "https://vendor.test/r?utm_source=x")
    assert said["stop"] == said["warn"] == ""
    assert (record["url"], record["title"], record["source_id"], record["grade"]) == ("https://vendor.test/r", "Big report", "vendor", "B")
    assert record["published_at"].startswith("2026-12-20T08:00")
    assert "1 CVEs, 1 ATT&CK IDs, 1 IOCs" in said["ok"]


def test_pdf_and_scanned_pdf():
    record, said, _ = look({"https://files.test/r.pdf": pdf("Malware report. C2 evil-c2[.]com " + FILLER)}, "https://files.test/r.pdf")
    assert record["title"] == "PDF report" and record["reader"] == "pdf" and record["grade"] == "F"
    assert "1 IOCs" in said["ok"] and "01 December 2026, taken from the PDF file" in said["ok"]
    assert "evil-c2" in reports.text_of(record)
    assert "may be a scan" in look({"https://files.test/r.pdf": pdf("")}, "https://files.test/r.pdf")[1]["stop"]
    assert "PDF can't be read" in look({"https://files.test/r.pdf": b"%PDF-1.4 rubbish"}, "https://files.test/r.pdf")[1]["stop"]


def test_linkedin_is_never_contacted():
    link = "https://www.linkedin.com/posts/someone_report-activity-7000000000000000000-abcd?utm_source=share&rcm=PERSONAL"
    record, said, web = look({}, link)
    assert record is None and "--found-at" in said["stop"] and web.asked == []
    record, said, web = look({}, link, text="New phishing wave, C2 evil-c2[.]com, seen since Monday in our telemetry")
    assert web.asked == [] and record["grade"] == "F" and "PERSONAL" not in json.dumps(record) and "nothing confirms" in said["warn"]
    record, _, web = look({"https://vendor.test/r": page()}, found_at=link)
    assert web.asked == ["https://vendor.test/r"] and record["via"] == [link.split("?")[0]]
    # nor through a redirect or a post
    away = httpx.Response(302, headers={"location": "https://www.linkedin.com/pulse/x"})
    assert "LinkedIn" in look({"https://short.test/x": away, "https://www.linkedin.com/pulse/x": page()}, "https://short.test/x")[1]["stop"]


def test_mastodon_post_leads_to_its_report():
    text = ('<p>Great read <a href="http://vendor.test/r?utm_medium=social">vendor</a> <a class="mention hashtag" href="https://masto.test/tags/cti">#cti</a> '
            '<a href="https://masto.test/@x" class="u-url mention">@x</a></p>')
    record, said, _ = look({API: toot(text), "https://vendor.test/r": page()}, POST)
    assert record["url"] == "https://vendor.test/r" and record["via"] == [POST] and record["source_id"] == "vendor"


def test_mastodon_post_with_several_links_or_none():
    two = '<a href="https://a.test/1">1</a> <a href="https://b.test/2">2</a>'
    assert "https://b.test/2" in look({API: toot(two)}, POST)[1]["stop"]
    known = '<a href="https://a.test/1">1</a> <a href="https://vendor.test/r">2</a>'
    assert look({API: toot(known), "https://vendor.test/r": page()}, POST)[0]["url"] == "https://vendor.test/r"
    record, said, _ = look({API: toot("<p>Seen in the wild: evil-c2[.]com malware</p>")}, POST)
    assert record["reader"] == "post" and record["url"] == POST and record["published_at"].startswith("2026-12-22") and "no report" in said["warn"]
    assert "Paste" in look({API: 401}, POST)[1]["stop"]


@pytest.mark.parametrize("pages, reason", [
    ({}, "HTTP 404"),
    ({"https://vendor.test/r": "<html><body>Please enable JavaScript</body></html>"}, "sign-in or a browser"),
    ({"https://vendor.test/r": httpx.Response(301, headers={"location": "https://vendor.test/"}), "https://vendor.test/": page()}, "home page"),
    ({"https://vendor.test/r": httpx.Response(302, headers={"location": "https://127.0.0.1/"})}, "not an IP address"),
])
def test_unreadable_reports_are_refused(pages, reason):
    record, said, web = look(pages)
    assert record is None and reason in said["stop"] and not any("127.0.0.1" in u for u in web.asked)


def test_warnings():
    old = page(head='<meta property="article:published_time" content="2024-01-01">')
    assert "More than a year old" in look({"https://vendor.test/r": old})[1]["warn"]
    assert "No publication date" in look({"https://vendor.test/r": page(head="")})[1]["warn"]
    assert "Published 05 December 2026" in look({"https://vendor.test/r": page(head="")}, when=date(2026, 12, 5))[1]["ok"]
    assert "date can't be right" in look({"https://vendor.test/r": page()}, when=date(2027, 12, 5))[1]["stop"]
    said = look({"https://vendor.test/r": page("<p>" + "Cakes and tea. " * 80 + "</p>")})[1]["warn"]
    assert "security topics" in said and "0 CVEs" in said
    assert "written plainly" in look({"https://vendor.test/r": page(f"<p>malware on evil-c2.com. {FILLER}</p>")})[1]["warn"]


def test_retelling_points_to_the_original():
    story = page(f'<p>As <a href="https://other.test/original">Other</a> writes, CVE-2026-1111 is used. {FILLER}</p>')
    record, said, _ = look({"https://vendor.test/r": story})
    assert "add that one instead" in said["warn"] and record["links"] == ["https://other.test/original"]      # not the link in the menu


def test_already_collected():
    assert "already collected" in look({"https://vendor.test/r": page()}, seen=[parse.item_id("http://www.vendor.test/r/")])[1]["stop"]


# ---------- in the pipeline ----------

def feed(*posts):
    return '<rss version="2.0"><channel><title>x</title>' + "".join(
        f"<item>{f'<title>{t}</title>' if t else ''}<link>{u}</link><pubDate>{(NOW - timedelta(days=d)):%a, %d %b %Y %H:%M:%S} GMT</pubDate>"
        f"<description><![CDATA[{b}]]></description></item>" for t, u, d, b in posts) + "</channel></rss>"


# As Mastodon 5 writes a link
REAL_LINK = ('<p><a href="https://www.lab.test/blog/a-long-address" target="_blank" rel="nofollow noopener" translate="no"><span class="invisible">'
             'https://www.</span><span class="ellipsis">lab.test/blog/a-lo</span><span class="invisible">ng-address</span></a></p>')


def pages(**extra):
    to = '<p>Worth reading: <a href="{}">link</a></p>'.format
    return {"https://vendor.test/feed": feed(("Vendor post", "https://vendor.test/post", 1, "malware")),
            "https://other.test/feed": feed(),
            "https://masto.test/@anna.rss": feed(("", "https://masto.test/@anna/1", 1, to("http://www.vendor.test/post/")),
                                                 ("", "https://masto.test/@anna/2", 1, to("https://blog.test/new")),
                                                 ("", "https://masto.test/@anna/3", 1, "<p>My cat</p>"),
                                                 ("", "https://masto.test/@anna/5", 1, to("https://games.test/news")),
                                                 ("", "https://masto.test/@anna/6", 1, "<p>New malware write-up</p>" + REAL_LINK),
                                                 ("", "https://masto.test/@anna/4", 1, "<p>New C2: evil-c2[.]com</p>")),
            "https://masto.test/@bob.rss": feed(("", "https://masto.test/@bob/1", 1, to("https://blog.test/new")),
                                                ("", "https://masto.test/@bob/2", 1, to("https://vendor.test/manual"))),
            **extra}


def go(store, web, now=NOW):
    with make_client(httpx.MockTransport(web)) as client:
        run_id, failures = pipeline.run(store, client, LIST, frozenset(), now=now, sleep=lambda s: None)
    assert failures == {}
    return run_id, everything(store, LIST, run_id)


def test_posts_are_matched_to_reports_and_added_reports_are_filed(tmp_path):
    store = LocalStore(tmp_path)
    record = look({"https://vendor.test/manual": page(head='<title>Mine</title>')}, "https://vendor.test/manual", found_at="https://www.linkedin.com/posts/x")[0]
    reports.queue(store, record)
    store.put("inbox/broken.json", b"{")
    run_id, text = go(store, Web(pages()))
    assert "Mine (vendor) · CVE-2026-1111 · 1 IOC\n" in text.split("GIR-3:")[1]      # even without a date
    private = text.split("WHERE YOU CAME ACROSS THEM")[1]
    assert "Mine · found at www.linkedin.com · shared by m_bob" in private and "Vendor post · shared by m_anna" in private
    assert "linkedin" not in text.split("WHERE YOU CAME ACROSS THEM")[0] and "m_bob" not in text.split("WHERE YOU CAME ACROSS THEM")[0]
    part = text.split("FROM PEOPLE YOU FOLLOW, NOT COLLECTED YET\n")[1]
    assert part.startswith("- Worth reading: link (blog.test, shared by m_anna, m_bob)\n  https://blog.test/new")
    assert "New C2: evil-c2[.]com (m_anna) · 1 IOC · no report linked" in part and "My cat" not in text and "games.test" not in text
    assert "- New malware write-up (www.lab.test, shared by m_anna)\n  https://www.lab.test/blog/a-long-address" in part
    rows = {i["value"]: i for i in pipeline.read_tables(store, "iocs") if i["source_id"] == "vendor"}
    assert rows["evil-c2.com"]["url"] == "https://vendor.test/manual" and rows["evil-c2.com"]["item_id"] == record["item_id"]
    assert store.list("inbox/") == ["inbox/broken.json"]
    # the same report later turns up in the vendor's feed, and in a repeated inbox entry
    reports.queue(store, record)
    later = pages(**{"https://vendor.test/feed": feed(("Mine", "https://vendor.test/manual", 0, "malware"))})
    second, _ = go(store, Web(later), NOW + timedelta(hours=10))
    assert [i for i in pipeline.read_tables(store, "items", run_id) if i["source_id"] == "vendor"] == []
    assert store.list("inbox/") == ["inbox/broken.json"]
    # replay
    keys = [f"{t}/year=2026/month=12/{run_id}.parquet" for t in ("items", "iocs")]
    before = [store.get(k) for k in keys]
    pipeline.replay(store, LIST, frozenset(), run_id)
    assert [store.get(k) for k in keys] == before


def test_crash_keeps_the_inbox(tmp_path, monkeypatch):
    store = LocalStore(tmp_path)
    reports.queue(store, look({"https://vendor.test/r": page()})[0])
    monkeypatch.setattr(pipeline, "_health", lambda *a: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        go(store, Web(pages()))
    assert len(store.list("inbox/")) == 1
    monkeypatch.undo()
    assert "Big report" in go(store, Web(pages()), NOW + timedelta(minutes=5))[1]


def test_command(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "load_config", lambda: (LIST, frozenset()))
    monkeypatch.setattr(cli, "open_store", lambda: LocalStore(tmp_path))
    monkeypatch.setattr(cli, "make_client", lambda: make_client(httpx.MockTransport(Web({"https://vendor.test/r": page()}))))
    cli.main(["add-report", "https://vendor.test/r", "--date", "2026-12-20", "--dry-run"])
    assert not LocalStore(tmp_path).list("inbox/")
    cli.main(["add-report", "https://vendor.test/r", "--date", "2026-12-20"])
    assert len(LocalStore(tmp_path).list("inbox/")) == 1


# ---------- Mastodon accounts as sources ----------

def add(pages, url):
    with make_client(httpx.MockTransport(Web(pages))) as client:
        entry, results = sources.inspect(client, url, [VENDOR], why="x", now=NOW, sleep=lambda s: None)
    return entry, " | ".join(t for _, t in results)


@pytest.mark.parametrize("url", ["https://masto.test/@Anna", "https://elsewhere.test/@Anna@masto.test", "https://masto.test/@Anna.rss"])
def test_account_becomes_a_source(url):
    posts = feed(*[("", f"https://masto.test/@Anna/{n}", n, f'<p>Malware news <a href="https://a.test/{n}">x</a></p>') for n in range(6)])
    entry, said = add({"https://masto.test/@Anna.rss": posts}, url)
    assert entry["url"] == "https://masto.test/@Anna.rss" and (entry["id"], entry["section"], entry["article"]) == ("m_anna", "social", "post")
    assert "100% of the newest 6 posts link" in said and sources.validate([], [entry]) == []


def test_pinned_posts_do_not_hide_a_busy_account():
    posts = [("", f"https://masto.test/@anna/{n}", n / 40, '<p>malware <a href="https://a.test/">x</a></p>') for n in range(20)]
    posts += [("", "https://masto.test/@anna/900", 700, "<p>pinned</p>")]
    assert "About 40 items a day" in add({"https://masto.test/@anna.rss": feed(*posts)}, "https://masto.test/@anna")[1]


def test_chatty_account_is_flagged_and_linkedin_refused():
    posts = feed(*[("", f"https://masto.test/@anna/{n}", n, "<p>Hello cyber</p>") for n in range(6)])
    assert "0% of the newest 6 posts link" in add({"https://masto.test/@anna.rss": posts}, "https://masto.test/@anna")[1]
    entry, said = add({}, "https://www.linkedin.com/company/x")
    assert entry is None and "add-report" in said


def test_only_keeps_research_from_a_mixed_feed(tmp_path):
    store = LocalStore(tmp_path)
    mixed = {**VENDOR, "only": "/research/"}
    web = Web({"https://vendor.test/feed": feed(("Wiper in Ukraine", "https://vendor.test/blog/research/wiper", 1, "malware"),
                                                ("What is MDR?", "https://vendor.test/blog/business/mdr?x=/research/", 1, "malware"))})
    with make_client(httpx.MockTransport(web)) as client:
        run_id, _ = pipeline.run(store, client, [mixed], frozenset(), now=NOW, sleep=lambda s: None)
    assert [i["title"] for i in pipeline.read_tables(store, "items")] == ["Wiper in Ukraine"]
    assert sources.validate([mixed], [{"id": "vendor", "only": "/blog/"}]) == []
    assert "only must be" in sources.validate([{**VENDOR, "only": "research*"}], [])[0]
