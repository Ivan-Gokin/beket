"""Reports a person adds one at a time: a vendor page, a PDF, a Mastodon post, or pasted text.

The unit is the report, never the post that mentions it. A checked report waits in inbox/ and the next run files it,
so only the scheduled run ever writes the state.
"""
import base64
import gzip
import json
import logging
import re
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit, urlunsplit

from . import parse
from .extract import extract
from .fetch import FetchError, address_problem, fetch, host_allowed
from .sources import TOPIC

log = logging.getLogger("cti")
INBOX = "inbox/"
MIN_TEXT, MIN_PASTED = 600, 40          # characters
OLD = 365                               # days
POST = re.compile(r"/@[^/]+/(\d{6,})/?")
LINKEDIN = ["linkedin.com", "lnkd.in"]


def waiting(store, client=None, sleep=None):
    """{key: record}. In a public store a record has no text, so its page is read again."""
    out = {}
    for key in store.list(INBOX):
        try:
            record = json.loads(store.get(key))
            if client and "body_gz_b64" not in record:
                record["body_gz_b64"] = _pack(_read_again(client, record, {"sleep": sleep} if sleep else {}))
            text_of(record)
            out[key] = record
        except (FetchError, ValueError, KeyError, TypeError, OSError) as err:
            log.warning("%s can't be read and was left in place (%s)", key, type(err).__name__)
    return out


def queue(store, record):
    kept = {k: v for k, v in record.items() if not store.public or k != "body_gz_b64"}
    store.put(f"{INBOX}{record['item_id']}.json", json.dumps(kept).encode())


def _pack(body):
    return base64.b64encode(gzip.compress(body, mtime=0)).decode()


def _read_again(client, record, opts):
    if record["reader"] == "post":
        return json.dumps(_mastodon(client, record["url"], opts)).encode()
    if record["reader"] == "cert_ua":
        return _cert_ua(client, record["url"], opts)
    return fetch(client, record["url"], **opts).body


def _cert_ua(client, url, opts):
    number = re.search(r"/(\d+)/?$", urlsplit(url).path)[1]
    return fetch(client, f"https://cert.gov.ua/api/articles/byId?id={number}&lang=uk", {"Accept": "application/json"}, **opts).body


def text_of(record):
    return _read(record["reader"], gzip.decompress(base64.b64decode(record["body_gz_b64"])))


def _read(reader, body):
    if reader == "pdf":
        return parse.pdf_text(body)[0]
    if reader == "cert_ua":
        return parse.cert_ua_text(body)
    if reader == "post":
        return parse.html_to_text(json.loads(body)["content"])
    text = body.decode("utf-8", "replace")
    return parse.html_to_text(text, page=True) if reader == "page" else text


def inspect(client, url, sources, state, ignore=frozenset(), text="", found_at="", when=None, title="", now=None, sleep=None):
    """Returns (record or None, results), like sources.inspect."""
    now = now or datetime.now(timezone.utc)
    opts = {"sleep": sleep} if sleep else {}
    out = []

    def say(level, message):
        out.append((level, message))
        return None, out

    for name, address in (("report", url), ("place you found it", found_at)):
        if (address or name == "report") and (bad := address_problem(address)):
            return say("stop", f"Address of the {name}: {bad}")
    url, found_at, text = _tidy(url), _tidy(found_at) if found_at else "", text.strip()
    if host_allowed(url, LINKEDIN) and not text:
        return say("stop", "LinkedIn's terms forbid reading it with software. Give the address of the report the post is about, and "
                           "put the post in --found-at. If the post itself is the report, paste its text")

    # A post is usually a pointer, so go to what it points to.
    reader, body, post = None, b"", None
    if not text and POST.fullmatch(urlsplit(url).path):
        try:
            post = _mastodon(client, url, opts)
        except (FetchError, ValueError, KeyError):
            return say("stop", "The server doesn't show this post to software. Paste its text instead")
        targets = parse.links(post["content"], url)
        known = [t for t in targets if _publisher(t, sources)]
        if len(targets) > 1 and len(known) != 1:
            return say("stop", "The post links to several pages. Add the one that is the report:\n" + "\n".join(f"      {t}" for t in targets[:8]))
        if targets:
            found_at, url, post = found_at or url, (known or targets)[0].replace("http://", "https://", 1), None
            say("ok", f"The post points to {url}, which is added as the report")
            if bad := address_problem(url):
                return say("stop", f"That link can't be used: {bad}")
            if host_allowed(url, LINKEDIN):
                return say("stop", "That link leads to LinkedIn, which can't be read by software")
        else:
            say("warn", "The post links to no report, so the post itself would be the only evidence")
            url, reader, body = post.get("url") or url, "post", json.dumps(post).encode()

    # Read it
    page_title, page_date, links, date_note = "", None, [], ""
    if text:
        reader, body = "pasted", text.encode()
        say("warn", "The text is pasted, so nothing confirms that it matches the page. It stays at grade F")
    elif not post:
        src = _publisher(url, sources)
        try:
            if src and src["article"] == "cert_ua" and (n := re.search(r"/(\d+)/?$", urlsplit(url).path)):
                r = fetch(client, f"https://cert.gov.ua/api/articles/byId?id={n[1]}&lang=uk", {"Accept": "application/json"}, **opts)
                reader = "cert_ua"
            else:
                r = fetch(client, url, **opts)
                landed = _tidy(r.url)
                if urlsplit(url).path not in ("", "/") and urlsplit(landed).path in ("", "/"):
                    return say("stop", f"That address now leads to the home page of {urlsplit(landed).hostname}")
                url = landed
                reader = "pdf" if r.body[:1024].lstrip().startswith(b"%PDF") else "page"
            body = r.body
            if host_allowed(url, LINKEDIN):
                return say("stop", "That address leads to LinkedIn, which can't be read by software")
            text = _read(reader, body)
        except (FetchError, ValueError, KeyError) as err:
            return say("stop", f"The report could not be read: {err}. You can paste its text instead")
        if reader == "pdf":
            _, page_title, page_date = parse.pdf_text(body)
            date_note = ", taken from the PDF file, so check it"
        elif reader == "page":
            page_title, page_date = parse.describe(body)
            links = parse.links(body.decode("utf-8", "replace"), url, page=True)
        if len(text) < MIN_TEXT:
            return say("stop", f"Only {len(text)} characters could be read. The page may need a sign-in or a browser"
                               f"{', or the PDF may be a scan' if reader == 'pdf' else ''}. You can paste the text instead")
    else:
        text, page_date = _read("post", body), parse.iso_date(post.get("created_at"))
    if reader == "pasted" and len(text) < MIN_PASTED:
        return say("stop", f"Only {len(text)} characters of text, too little to keep")

    record_id = parse.item_id(url)
    if record_id in state["seen"]:
        return say("stop", "This report is already collected")

    # Who and when
    src, host = _publisher(url, sources), (urlsplit(url).hostname or "").removeprefix("www.")
    grade = src["grade"] if src and reader != "pasted" else "F"
    say("ok", f"Publisher: {src['id']}, a source on your list, grade {grade}" if src else f"Publisher: {host}, not on your list, grade F")
    title = " ".join((title or page_title or "").split()) or parse.headline(text)
    say("ok", f"Title: {title[:200]}")
    published = datetime(when.year, when.month, when.day, tzinfo=timezone.utc) if when else page_date
    if published and not datetime(1990, 1, 1, tzinfo=timezone.utc) <= published <= now + timedelta(days=1):
        if when:
            return say("stop", "The date can't be right")
        published = None
    if not published:
        say("warn", "No publication date found. Give it with --date if you know it")
    else:
        old = (now - published).days > OLD
        say("warn" if old else "ok", f"Published {published:%d %B %Y}{date_note if not when else ''}"
                                     + (". More than a year old, so its IOCs have probably expired" if old else ""))

    # What it's worth
    if not TOPIC.search(f"{title}\n{text}"):
        say("warn", "It doesn't mention security topics")
    found = extract(f"{title}\n{text}", ignore, [host])
    iocs = sum(i["status"] != "mention" for i in found["iocs"])
    plain = sum(i["status"] == "mention" for i in found["iocs"])
    say("ok" if iocs or found["cves"] or found["ttps"] or found["uacs"] else "warn",
        f"Found {len(found['cves'])} CVEs, {len(found['ttps'])} ATT&CK IDs, {iocs} IOCs")
    if plain and not iocs:
        say("warn", f"{plain} addresses or names are written plainly, not defanged, so they are kept as mentions, not IOCs")
    cited = [u for u in links if (p := _publisher(u, sources)) and p.get("section") in ("alerts", "research") and (not src or p["id"] != src["id"])]
    if cited:
        say("ok" if iocs else "warn", f"It cites {cited[0]}" + (f" and {len(cited) - 1} more" if len(cited) > 1 else "")
            + ("" if iocs else ". If it only retells that report, add that one instead"))

    return {"item_id": record_id, "url": url, "title": title[:300], "published_at": published.isoformat() if published else None,
            "source_id": src["id"] if src else host, "grade": grade, "hosts": [host], "via": [found_at] if found_at else [],
            "links": cited[:30], "reader": reader, "added_at": now.isoformat(),
            "body_gz_b64": _pack(body)}, out


def _tidy(url):
    p = urlsplit(url.strip())
    if host_allowed(url, ["linkedin.com"]):     # its links carry data about who shared them
        return urlunsplit((p.scheme, p.netloc, p.path, "", ""))
    return parse.canonical_url(url)


def _publisher(url, sources):
    return next((s for s in sources if s["kind"] in ("rss", "page") and s["section"] != "social" and host_allowed(url, s["hosts"])), None)


def _mastodon(client, url, opts):
    """Read a public post through the server's own API."""
    number = POST.fullmatch(urlsplit(url).path)[1]
    post = json.loads(fetch(client, f"https://{urlsplit(url).hostname}/api/v1/statuses/{number}", {"Accept": "application/json"}, **opts).body)
    if address := post.get("url"):
        post["url"] = None if address_problem(address) else address
    return {"content": post["content"], "url": post.get("url"), "created_at": post.get("created_at")}
