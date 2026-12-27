"""Turn stored responses into plain items."""
import calendar
import io
import hashlib
import json
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

import feedparser
from bs4 import BeautifulSoup

TRACKING = {"ref", "fbclid", "gclid", "mc_cid", "mc_eid", "cmpid"}
NOT_REPORTS = ("youtube.com", "youtu.be", "twitter.com", "x.com", "linkedin.com", "facebook.com", "instagram.com", "reddit.com",
               "t.me", "bsky.app", "threads.net", "whatsapp.com", "wikipedia.org", "attack.mitre.org", "cve.org", "nvd.nist.gov")
BLOCKS = ["p", "div", "li", "tr", "td", "th", "br", "pre", "h1", "h2", "h3", "h4", "h5", "h6",
          "section", "article", "table", "ul", "ol", "blockquote"]


def canonical_url(url):
    p = urlsplit(url.strip())
    query = sorted((k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
                   if k.lower() not in TRACKING and not k.lower().startswith("utm_"))
    return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/"), urlencode(query), ""))


def item_id(url):
    """The same for http and https, with and without www, so a post matches the report it links to."""
    address = canonical_url(url).split("://", 1)[-1].removeprefix("www.")
    return hashlib.sha256(address.encode()).hexdigest()[:32]


def _content(html, page):
    soup = BeautifulSoup(html or "", "lxml")
    for tag in soup(["script", "style", "noscript", "svg"] +
                    (["nav", "header", "footer", "aside", "form"] if page else [])):
        tag.decompose()
    root = soup
    if page:
        options = soup.find_all(["article", "main"])
        root = max(options, key=lambda t: len(t.get_text()), default=soup.body or soup)
    return root


def links(html, base, page=False):
    """Links to other sites inside the text, in order, without share buttons, profiles and hashtags."""
    own, out = (urlsplit(base).hostname or "").removeprefix("www."), []
    for a in _content(html, page).find_all("a", href=True):
        url = urljoin(base, a["href"].strip())
        try:
            p = urlsplit(url)
            host = (p.hostname or "").removeprefix("www.")
        except ValueError:
            continue
        if (p.scheme not in ("http", "https") or "." not in host or host == own or host.endswith("." + own)
                or {"mention", "hashtag"} & set(a.get("class") or []) or p.path.startswith("/@")
                or any(host == h or host.endswith("." + h) for h in NOT_REPORTS)):
            continue
        url = canonical_url(url)
        if url not in out:
            out.append(url)
    return out


def html_to_text(html, page=False):
    root = _content(html, page)
    # Break lines at block tags only, so evil<b>[.]</b>com stays in one piece.
    for tag in root.find_all(BLOCKS):
        tag.append("\n")
    lines = (" ".join(line.split()) for line in root.get_text().splitlines())
    return "\n".join(line for line in lines if line)


def _when(entry):
    for name in ("published", "updated"):
        if entry.get(f"{name}_parsed"):
            return datetime.fromtimestamp(calendar.timegm(entry[f"{name}_parsed"]), timezone.utc)
        if entry.get(name):
            try:
                d = parsedate_to_datetime(entry[name])
                return d.astimezone(timezone.utc) if d.tzinfo else d.replace(tzinfo=timezone.utc)
            except (ValueError, TypeError):
                pass
    return None


def parse_feed(body):
    """Return a list of items, or raise ValueError if this isn't a feed."""
    feed = feedparser.parse(body)
    if not feed.entries and not feed.get("version"):
        raise ValueError("not a feed")
    items = []
    for e in feed.entries:
        url = e.get("link", "").strip()
        if urlsplit(url).scheme not in ("http", "https"):
            continue
        summary = html_to_text(e.get("summary", ""))
        full = "\n".join(html_to_text(c.get("value", "")) for c in e.get("content", []))
        items.append({"item_id": item_id(url), "url": url, "published_at": _when(e),
                      "title": html_to_text(e.get("title", "")).replace("\n", " ") or headline(full or summary),
                      "summary": summary[:600], "text": full if len(full) > len(summary) else summary,
                      "links": links("".join([e.get("summary", "")] + [c.get("value", "") for c in e.get("content", [])]), url)})
    return items


def headline(text):
    """Posts have no title, so use how they begin."""
    text = " ".join(re.sub(r"https?://\S+", " ", text).split())
    return (text if len(text) <= 120 else text[:117].rsplit(" ", 1)[0] + "...") or "(no title)"


def pdf_text(body):
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError
    try:
        reader = PdfReader(io.BytesIO(body))
        text = "\n".join(page.extract_text() or "" for page in reader.pages[:300])
        info = reader.metadata
        return text, (info.title or "" if info else ""), (info.creation_date if info else None)
    except (PyPdfError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as err:
        raise ValueError(f"the PDF can't be read ({type(err).__name__})") from None


def _kev_title(v):
    name = v["vulnerabilityName"].removesuffix(" Vulnerability")
    return name if v["product"].lower() in name.lower() else f"{v['vendorProject']} {v['product']}: {name}"


CHECK_FIRST = "CISA asks to look for signs of a break-in"


def _vendor_notice(entry):
    """The first address in CISA's notes that isn't CISA's own or NIST's: normally the vendor's notice."""
    for url in re.findall(r"https://[^\s;]+", entry.get("notes") or ""):
        if not re.match(r"https://(?:www\.cisa\.gov|nvd\.nist\.gov)/", url):
            return url
    return ""


def parse_kev(body):
    data = json.loads(body)
    return {v["cveID"]: {"due": v["dueDate"], "added": v["dateAdded"],
                         "title": _kev_title(v), "notice": _vendor_notice(v), "check": v.get("forensicTriage") == "Yes"}
            for v in data["vulnerabilities"]}


def parse_epss(body):
    return {row["cve"]: float(row["epss"]) for row in json.loads(body)["data"]}


PICTURE = re.compile(r"data:image/[\w+.-]+;base64,[A-Za-z0-9+/=]+")


def cert_ua_text(body):
    """CERT-UA's article API answers in JSON, or XML if it ignores the Accept header."""
    raw = PICTURE.sub("", body.decode("utf-8", "replace")).lstrip("\ufeff \r\n")
    if raw.startswith("{"):
        d = json.loads(raw)
        return html_to_text(f"{d.get('description') or ''}<p></p>{d.get('text') or ''}")
    soup = BeautifulSoup(raw, "xml")
    parts = [t.get_text() for t in soup.find_all(["description", "text"], limit=2)]
    if not parts:
        raise ValueError("unexpected article format")
    return html_to_text("<p></p>".join(parts))


def iso_date(value):
    if not isinstance(value, str):
        return None
    try:
        d = datetime.fromisoformat(value.strip())
    except ValueError:
        return None
    return d.astimezone(timezone.utc) if d.tzinfo else d.replace(tzinfo=timezone.utc)


def describe(body):
    """Title and publication date from what the page says about itself."""
    soup = BeautifulSoup(body.decode("utf-8", "replace"), "lxml")

    def meta(*names):
        for n in names:
            tag = soup.find("meta", attrs={"property": n}) or soup.find("meta", attrs={"name": n}) or soup.find("meta", attrs={"itemprop": n})
            if tag and tag.get("content"):
                return tag["content"]
        return ""

    title = meta("og:title", "twitter:title") or (soup.title.get_text() if soup.title else "")
    stamps = [meta("article:published_time", "datePublished", "date", "publish-date", "dc.date")]
    for script in soup.find_all("script", type="application/ld+json"):
        stamps += re.findall(r'"datePublished"\s*:\s*"([^"]+)"', script.get_text())[:1]
    stamps += [t["datetime"] for t in soup.select("article time[datetime], main time[datetime]")[:1]]
    return title, next((d for d in map(iso_date, stamps) if d), None)


# ---------- pages that list articles but have no feed ----------

MONTHS = {p: n for n, names in enumerate((
    "jan січ", "feb fév fev лют", "mar бер", "apr avr квіт", "may mai трав", "jun juin чер", "jul juil лип", "aug aoû aou серп",
    "sep вер", "oct жовт", "nov лист", "dec déc груд"), 1) for p in names.split()}
DATES = (r"(?P<y>20\d\d)-(?P<m>\d\d)-(?P<d>\d\d)", r"\b(?P<d>\d\d)\.(?P<m>\d\d)\.(?P<y>20\d\d)",
         r"\b(?P<d>\d{1,2})(?:st|nd|rd|th|er)?\.?\s+(?P<m>[^\W\d_]{3,10})\.?,?\s+(?P<y>20\d\d)",
         r"\b(?P<m>[^\W\d_]{3,10})\.?\s+(?P<d>\d{1,2})(?:st|nd|rd|th)?,?\s+(?P<y>20\d\d)")


def text_date(text):
    """The first date written out in English, French, Ukrainian or ISO style. 01/02/2026 is ambiguous and ignored."""
    found = []
    for pattern in DATES:
        for m in re.finditer(pattern, text):
            month = int(m["m"]) if m["m"].isdigit() else next((n for p, n in MONTHS.items() if m["m"].lower().startswith(p)), 0)
            try:
                found.append((m.start(), datetime(int(m["y"]), month, int(m["d"]), tzinfo=timezone.utc)))
            except ValueError:
                continue
    return min(found)[1] if found else None


def parse_page(body, base, only):
    """Return the articles a page lists: links on the same site with `only` in their path."""
    soup = BeautifulSoup(body.decode("utf-8", "replace"), "lxml")
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "form"]):
        tag.decompose()
    site, here, anchors = (urlsplit(base).hostname or "").removeprefix("www."), urlsplit(base).path.rstrip("/"), {}
    for a in soup.find_all("a", href=True):
        try:
            url = urljoin(base, a["href"].strip())
            p = urlsplit(url)
        except ValueError:
            continue
        if p.scheme in ("http", "https") and (p.hostname or "").removeprefix("www.") == site and only in p.path and p.path.rstrip("/") != here:
            anchors.setdefault(item_id(url), (canonical_url(url), []))[1].append(a)
    mine = {id(a): key for key, (_, tags) in anchors.items() for a in tags}
    items = []
    for key, (url, tags) in anchors.items():
        # The card is the largest block around the link that holds no other article's link.
        card = tags[0]
        while card.parent and card.parent.name not in ("body", "html", "[document]") and \
                {mine[id(a)] for a in card.parent.find_all("a") if id(a) in mine} == {key}:
            card = card.parent
        heads = [h.get_text(" ", strip=True) for box in (*tags, card) for h in box.find_all(["h1", "h2", "h3", "h4", "h5"])]
        title = next((h for h in heads if h), "") or max((a.get_text(" ", strip=True) for a in tags), key=len)
        if not title:
            continue
        text = card.get_text(" ", strip=True).replace(title, " ", 1)        # a date in the title isn't the publication date
        stamp = card.find("time", datetime=True)
        items.append({"item_id": key, "url": url, "title": " ".join(title.split())[:300], "summary": " ".join(text.split())[:600],
                      "text": " ".join(text.split()), "links": [],
                      "published_at": (iso_date(stamp["datetime"]) if stamp else None) or text_date(text)})
    if not items:
        raise ValueError(f"no links with {only} on the page, which may have changed")
    return items


def items_of(src, body):
    """The items of a source, whether it is a feed or a watched page."""
    if src["kind"] == "page":
        return parse_page(body, src["url"], src["only"])
    only = src.get("only", "")
    return [i for i in parse_feed(body) if only in urlsplit(i["url"]).path]
