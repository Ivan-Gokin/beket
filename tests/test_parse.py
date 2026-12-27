from datetime import datetime, timezone

import pytest

from cti import parse


def rss(items, head=""):
    return f'<?xml version="1.0"?>{head}<rss version="2.0"><channel><title>t</title>{items}</channel></rss>'.encode()


def test_canonical_url():
    a = parse.item_id("https://Blog.example.com/Post/?utm_source=x&b=2&a=1#top")
    assert a == parse.item_id("https://blog.example.com/Post?a=1&b=2")
    assert a != parse.item_id("https://blog.example.com/post?a=1&b=2")


@pytest.mark.parametrize("text,hour", [("Mon, 21 Dec 2026 16:48:57 CET", None), ("Tue, 22 Dec 2026 15:20:07 GMT", 15),
                                       ("2026-12-22T21:00:00Z", 21), ("Wed, 23 Dec 2026 10:00:10 -0500", 15)])
def test_date_formats_seen_in_real_feeds(text, hour):
    got = parse.parse_feed(rss(f"<item><title>a</title><link>https://e.org/1</link><pubDate>{text}</pubDate></item>"))
    when = got[0]["published_at"]
    assert when is not None and when.year == 2026 and when.month == 12
    if hour is not None:
        assert when.hour == hour


def test_html_page_is_not_a_feed():
    with pytest.raises(ValueError):
        parse.parse_feed(b"<!doctype html><html><body><h1>Blog</h1></body></html>")


def test_external_entities_are_not_read(tmp_path):
    secret = tmp_path / "secret"
    secret.write_text("TOPSECRET")
    head = f'<!DOCTYPE r [<!ENTITY x SYSTEM "file://{secret}">]>'
    got = parse.parse_feed(rss("<item><title>a &x; b</title><link>https://e.org/1</link></item>", head))
    assert "TOPSECRET" not in str(got)


def test_script_links_are_dropped():
    assert parse.parse_feed(rss("<item><title>a</title><link>javascript:alert(1)</link></item>")) == []


def test_defanged_text_survives_inline_tags():
    page = "<nav>menu.com</nav><article><p>C2: evil<b>[.]</b>com</p><p>next</p></article>"
    assert parse.html_to_text(page, page=True) == "C2: evil[.]com\nnext"


def test_cert_ua_json_and_xml():
    as_json = '{"id":1,"description":"<p>Коротко</p>","text":"<p>evil[.]com</p>"}'.encode()
    as_xml = "<FullArticleDTO><id>1</id><description>&lt;p&gt;Коротко&lt;/p&gt;</description>" \
             "<text>&lt;p&gt;evil[.]com&lt;/p&gt;</text></FullArticleDTO>".encode()
    assert parse.cert_ua_text(as_json) == parse.cert_ua_text(as_xml) == "Коротко\nevil[.]com"


def test_kev_dates():
    body = b'{"vulnerabilities":[{"cveID":"CVE-1-1","vendorProject":"V","product":"P","vulnerabilityName":"N",' \
           b'"dateAdded":"2026-12-20","dueDate":"2026-12-23"}]}'
    assert parse.parse_kev(body)["CVE-1-1"] == {"due": "2026-12-23", "added": "2026-12-20", "title": "V P: N", "notice": "", "check": False}
    assert datetime.fromisoformat("2026-12-20").replace(tzinfo=timezone.utc)
