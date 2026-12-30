"""The bulletin that goes to the site, and the material it is written from."""
import json
import re
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import yaml

from cti import bulletin, cleanup, girs, material, method, site, topics
from cti.parse import item_id
from test_landscape import store  # noqa: F401
from test_site import folder, full  # noqa: F401

NOW = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
EN = """# Weekly bulletin, 24-31.12.2026

[TLP:CLEAR](https://www.first.org/tlp/)

## This week

- [ ] **Update** Acme < 2.1 & others

## GIR-1. Attacks on Ukraine

### [A made-up group sends made-up letters](https://vendor.test/letters) - Vendor [B2]

The report doesn't say who sent them.

- [ ] **IOC:** [AlienVault OTX](https://otx.alienvault.com/pulse/1).

<details><summary>How it works</summary>

1. A letter comes.
2. Someone opens it.

</details>

## GIR-3. Exploited flaws

The rest is up to you: [how to](planning.html#follow).

| Product | What to do | Flaws |
| --- | --- | --- |
| **Operating systems** | | |
| [Acme OS](https://acme.test/notice) [B1] | **Update** to 2.1 | Code execution ([CVE-2026-1234](https://www.cve.org/CVERecord?id=CVE-2026-1234), **KEV**) |
| **Mail servers:** none this week | | |
"""
UK = EN.replace("Weekly bulletin", "Бюлетень розвідки кіберзагроз").replace("A made-up group sends made-up letters", "Вигадана група надсилає вигадані листи").replace("How it works", "Як це працює")


@pytest.fixture
def issued(folder):  # noqa: F811
    (folder / "bulletins").mkdir()
    for lang, text in (("en", EN), ("uk", UK)):
        (folder / "bulletins" / f"2026-12-31.{lang}.md").write_text(text, "utf-8")
    return folder


def test_a_bulletin_on_the_site(full, issued):  # noqa: F811
    site.approve(full)            # a brief written by rules, four days older
    (issued / "my_site.yaml").write_text("pages: {products: 2026-12-29, scales: 2026-12-29}")
    files = site.Site(full, topics.load(full), NOW, folder=issued).files()
    page = files["brief-2026-12-31.html"]
    assert '<a href="https://vendor.test/letters">Вигадана група надсилає вигадані листи</a>' in page and 'href="analysis.html#scales" aria-label="[B2] - оцінка">[B2]</a>' in page
    assert page.count("<h2 id=") == page.count('<li class="h2">') == 3 and "Acme &lt; 2.1 &amp; others" in page and re.search(r'<summary aria-label="[^":]+: [^"]+">', page)
    assert re.search(r'<tr class="kind"><th[^>]*colspan="3"><b>Operating systems</b>', page) and "**" not in page
    assert 'id=follow>' in files["planning.html"]
    assert "https://vendor.test/letters" in files["en/archive.html"] and "Weekly bulletin, 24-31.12.2026" in files["en/feed.xml"]
    (issued / "my_landscape.yaml").write_text("groups: [{name: Turla, reviewed: 2026-12-27}]")
    files = site.Site(full, topics.load(full), NOW, folder=issued).files()
    front = files["en/index.html"]
    assert front.index("<h1>Weekly bulletin") < front.index("<b>Update</b> Acme") < front.index('href="https://vendor.test/letters"') < front.index("Was it useful?") < front.index('id="earlier"') < front.index("class=big") < front.index('id="about"')
    assert front.count("<h1") == 1 and front.count("<div") == front.count("</div>") and 'aria-current="page">Bulletin' in front and front.count('href="brief-2026-12-27.html"') == 1
    assert 'template=feedback-en.yml"' in files["en/brief-2026-12-31.html"] and 'template=feedback-uk.yml"' in files["brief-2026-12-31.html"] and "<description>A made-up group sends made-up letters</description>" in files["en/feed.xml"]
    files = site.Site(full, topics.load(full), NOW, folder=issued, address="https://me.test/s").files()
    wrong = lambda name: re.findall(r'href="([^"]*template=report\.yml[^"]*)"', files[name])
    assert wrong("planning.html")[0].endswith("page=https%3A%2F%2Fme.test%2Fs%2Fplanning.html") and wrong("index.html") == wrong("brief-2026-12-31.html") and wrong("en/index.html")[0].endswith("%2Fen%2Fbrief-2026-12-31.html")
    assert any("Acme OS" in files[p] and "Update to 2.1" in files[p] for p in files if p.startswith("en/") and p.endswith(".html") and "brief" not in p)


@pytest.mark.parametrize("old, new, says", [
    ("[TLP:CLEAR](https://www.first.org/tlp/)", "", "TLP"), ("TLP:CLEAR", "TLP:AMBER", "TLP"), ("A letter comes.", "A letter comes from 45.77.12.9.", "indicator"), ("A letter comes.", "A letter comes from 45[.]77[.]12[.]9.", "indicator"),
    ("who sent them", "[no data]", "square brackets"), ("https://vendor.test/letters", "https://www.bleepingcomputer.com/news/x", "news site"), ("https://vendor.test/letters", "http://vendor.test/letters", "https://"),
    ("(https://acme.test/notice)", "(javascript:alert)", "https://"), ("</details>", "", "not closed"), ("- Vendor [B2]", "", "news heading"), ("A letter comes.", "<script>x</script>", "HTML"), ("| **Mail servers:** none this week | | |", "| x |", "table"),
    ("# Weekly", "Weekly", "title")])
def test_what_must_not_go_out(old, new, says):
    assert not bulletin.problems(EN) and not bulletin.problems(UK)
    assert old in EN and any(says in p for p in bulletin.problems(EN.replace(old, new))), bulletin.problems(EN.replace(old, new))


@pytest.mark.parametrize("old, new, says", [("CVE-2026-1234", "CVE-2026-9999", "CVEs"), ("[B2]", "[A2]", "marks"), ("Mail servers", "Mail", "")])
def test_both_languages_say_the_same(issued, old, new, says):
    (issued / "bulletins" / "2026-12-31.en.md").write_text(EN.replace(old, new), "utf-8")
    if says:
        with pytest.raises(SystemExit, match=says):
            bulletin.load("2026-12-31", issued)
    else:
        assert set(bulletin.load("2026-12-31", issued)) == {"en", "uk"}
    (issued / "bulletins" / "2026-12-31.en.md").unlink()
    with pytest.raises(SystemExit, match="missing"):
        bulletin.load("2026-12-31", issued)


def test_the_front_page_leads_to_the_parts(full, issued):  # noqa: F811
    """Counters, main points, flags and marks are links into the issue; an old issue says that there is a newer one."""
    more = EN.replace("- [ ] **Update** Acme < 2.1 & others", "- [ ] **Update first:** Acme OS. Save the logs.\n- [ ] **If someone got in:**\n  - change the keys;").replace("The report doesn't say", "**On the map:** Letters - a lure\n\nThe report doesn't say") \
        .replace("**KEV**) |", "**KEV**) |\n| [Duck DB](https://acme.test/duck) [B2] | **Update** to 3. **Until then:** run `duck-stop.sh` | Leak ([CVE-2026-2345](https://www.cve.org/CVERecord?id=CVE-2026-2345), PoC). **Attacked**: see GIR-1 |")
    assert not bulletin.problems(more)
    for day, text in (("2026-12-24", EN), ("2027-01-07", more), ("2027-01-14", more)):
        for lang in ("en", "uk"):
            (issued / "bulletins" / f"{day}.{lang}.md").write_text(text, "utf-8")
    (issued / "look").mkdir(exist_ok=True)
    (issued / "look" / "map.webp").write_bytes(b"")
    (issued / "look" / "logo.en.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    files = site.Site(full, topics.load(full), NOW, folder=issued).files()
    front, old = files["en/index.html"], files["en/brief-2026-12-31.html"]
    assert '<a href="#cve-2026-1234">Acme OS</a>' in front and '<tr id=cve-2026-1234>' in front and '<span class="tag first">Update first</span>' in front and '<ul class="sub"><li>change the keys;</li></ul>' in front
    assert '<b>1</b> <span>to update first' in front and '<a href="#cve-2026-2345">Duck DB</a></p>' in front and 'href="#poc"' in front and '<span class="line"><b>Until then:</b> run <code>duck-stop.sh</code></span>' in front
    assert front.count('class="pin home at1" href="#letters"') == 2 and "On the map" not in front and '<span class="tag att">Attacked</span>: see <a href="#gir-1">' in front
    assert '<dt>IOC</dt>' in front and '<img src="../look/logo.en.svg" alt="' in front and 'src="logo' not in files["index.html"]
    assert "There is a newer one" in old and "There is a newer one" not in files["en/brief-2027-01-14.html"] + front and old.count('class="neighbours"') == 1 and 'href="brief-2027-01-07.html"' in old and 'href="brief-2026-12-24.html"' in old
    ids, to = set(re.findall(r'id="?([\w-]+)', front)), set(re.findall(r'href="#([\w-]+)"', front))
    assert to <= ids, to - ids


def item(n, section, title, days=1, **more):
    return {"item_id": n if section == "kev" else item_id(f"https://blog.test/{n}"), "source_id": "blog", "section": section, "grade": "B", "title": title, "url": f"https://blog.test/{n}", "summary": "", "published_at": NOW - timedelta(days=days), "gir": "", "topics": [], "cves": [], "kev_cves": [], "kev_due": None,
            "ttps": [], "groups": [], "links": [], "ioc_count": 0, "epss_max": None, **more}


def test_the_material(store, monkeypatch):  # noqa: F811
    stored = [item("a", "research", "New letters", gir="GIR-1", ttps=["T1059.001"]), item("b", "news", "Letters again", gir="GIR-1", links=["https://blog.test/a"]),
              item("c", "news", "MongoDB flaw CVE-2026-5555", gir="GIR-3", cves=["CVE-2026-5555"], summary="A proof of concept is public."),
              item("kev:CVE-2026-1", "kev", "Linux Kernel Race Condition", days=7.4, cves=["CVE-2026-1"], kev_cves=["CVE-2026-1"]), item("kev:CVE-2026-2", "kev", "Quantum CatDV Injection", cves=["CVE-2026-2"], kev_cves=["CVE-2026-2"]),
              item("d", "news", "mailcow Warns of Attacks Targeting SOGo Flaw"), item("e", "news", "Hackers Exploit Coinbase Bug"), item("f", "news", "Kali Linux 2026.4 released"),
              item("old", "research", "Old letters", days=9, gir="GIR-1")]
    monkeypatch.setattr(material, "read_tables", lambda *a: stored)
    fresh = {"vulnerabilities": [{"cveID": c, "vendorProject": "SonicWall", "product": "SMA1000", "vulnerabilityName": "SonicWall SMA1000 Authentication Bypass Vulnerability", "dateAdded": d, "dueDate": "2027-01-03", "notes": ""}
                                 for c, d in (("CVE-2026-3", "2026-12-31"), ("CVE-2026-4", "2026-12-01"))]}
    record = {"cveMetadata": {"datePublished": "2026-12-20T00:00:00Z"}, "containers": {"cna": {"affected": [{"vendor": "Acme", "product": "OS", "versions": [{"status": "affected", "version": "0", "lessThan": "2.1"}]}], "references": [{"url": "https://acme.test"}]}}}
    answer = lambda r: httpx.Response(200, json=fresh) if "kev.test" in str(r.url) else httpx.Response(200, json=record) if r.url.path.endswith("CVE-2026-1.json") else httpx.Response(404)
    feeds = [{"id": "kev", "kind": "kev", "url": "https://kev.test/k.json", "grade": "A"}, {"id": "blog", "kind": "rss", "name": "The Blog", "section": "research", "hosts": ["blog.test"]}]
    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        found = material.build(store, NOW, girs.Requirements(), feeds, client)
    json.dumps(found)
    assert [(r["title"], r["source"], r["retold"]) for r in found["reports"]["GIR-1"]] == [("New letters", "The Blog", 1)] and found["reports"]["GIR-1"][0]["controls"]
    assert {f["cve"]: f["why"] for f in found["flaws"]} == {"CVE-2026-1": ["in KEV"], "CVE-2026-3": ["in KEV"], "CVE-2026-5555": ["public exploit"]}
    by = {f["cve"]: f for f in found["flaws"]}
    assert by["CVE-2026-1"]["fixed"] == ["2.1"] and "error" in by["CVE-2026-3"] and by["CVE-2026-5555"]["notice"] == ""         # a news site is no notice
    assert [(n["type"], n["title"][:7]) for n in found["flaws_to_look_up"]] == [("Mail servers", "mailcow")]
    assert found["exploited_elsewhere"] == ["Quantum CatDV Injection"] and [n["title"] for n in found["only_in_the_news"]] == ["MongoDB flaw CVE-2026-5555"]


def test_what_was_already_said(issued):
    assert bulletin.covered(issued) == {"https://vendor.test/letters": "2026-12-31", "CVE-2026-1234": "2026-12-31"} and bulletin.covered(issued / "nowhere") == {}


def test_the_controls_have_names():
    table = material.read("nist.yaml")
    assert {c for found in table["techniques"].values() for c in found} == set(table["names"])


def test_the_archive_the_feed_and_the_marks(full, issued):  # noqa: F811
    note = "**Уточнено 02.01.2027:** acme: видаліть `setup.cgi`.\n\n**Уточнено 01.01.2027:** нова версія.\n\n"
    text = UK.replace("## This week\n\n- [ ] **Update** Acme < 2.1 & others", f"{note}## This week\n\n- [ ] **Оновити першими:** Acme OS")
    (issued / "bulletins" / "2026-12-31.uk.md").write_text(text, "utf-8")
    (issued / "bulletins" / "2026-12-31.en.md").write_text(text.replace("Уточнено", "Corrected on").replace("Оновити першими", "Update first").replace("Вигадана група надсилає вигадані листи", "A made-up group"), "utf-8")
    (issued / "my_site.yaml").write_text("pages: {pipeline: 2026-12-29}")
    files = site.Site(full, topics.load(full), NOW, folder=issued).files()
    archive = files["archive.html"]
    assert '<a href="brief-2026-12-31.html#cve-2026-1234">Acme OS</a><span class="s">CVE-2026-1234</span>' in archive and ">acme.test</a>" in archive
    assert re.search(r'<a href="brief-2026-12-31.html#(h\d+)">Вигадана група', archive)[1] == re.search(r'id="(h\d+)"><a href="https://vendor.test/letters"', files["brief-2026-12-31.html"])[1]
    assert "AlienVault" in re.search(r'data-also="([^"]*)"[^\n]*Вигадана група', archive)[1]         # a name that only the text has
    feed = files["feed.xml"]
    assert re.findall(r"<guid>[^<]*?([^</]+)</guid>", feed) == ["brief-2026-12-31.html#d2027-01-02", "brief-2026-12-31.html#d2027-01-01", "brief-2026-12-31.html"]
    assert "<description>Acme: видаліть setup.cgi.</description>" in feed and "<description>Оновити першими: Acme OS. Вигадана" in feed
    page = files["index.html"]
    assert page.count('<details class="fix"') == 2 and '<details class="fix" id="d2027-01-02" open>' in page and 'id="d2027-01-01">' in page
    meaning = "Є публічний код, працездатність не перевірено"
    assert page.count(meaning) == 1 and files["release.html"].count(meaning) == 1 and 'href="release.html#marks"' in page          # one text in two places
    assert page.index("Acme OS</a>") < page.index('<details class="fix"') and '<a class="fixed" href="#d2027-01-02">Уточнено 02.01.2027</a>' in page          # the actions first, a line at the top leads to what changed
    assert not any("&amp;#" in f.partition("</title>")[0] for name, f in files.items() if name.endswith(".html"))


def test_a_new_item_leaves_the_other_addresses_alone():
    pin = "\n\n**On the map:** Duck RAT - trojan\n"
    one = EN.replace(" - Vendor [B2]\n", " - Vendor [B2]" + pin)
    more = one.replace("### [A made-up", "### [Another](https://vendor.test/b) - Vendor [B2]\n\n**On the map:** Goose - trojan\n\n### [A made-up").replace("| [Acme OS]", "| [Duck DB](https://duck.test/) [B2] | **Update** | Leak (CVE-2026-9, PoC) |\n| [Mail](https://m.test/) [B2] | **Update** | Leak |\n| [Mail 2](https://m.test/) [B2] | **Update** | Leak |\n| [Acme OS]")
    (heads, rows), (heads2, rows2) = (bulletin.anchors(bulletin.parse(t)) for t in (one, more))
    assert list(heads.values()) == ["h1", "gir-1", "duck-rat", "gir-3"] and list(rows.values()) == ["cve-2026-1234"]
    assert list(heads2.values()) == ["h1", "gir-1", "goose", "duck-rat", "gir-3"] and list(rows2.values())[1:] == ["mail", "p3", "cve-2026-1234"]


def test_the_languages_must_agree_on_versions_and_marks(issued):  # noqa: F811
    path = issued / "bulletins" / "2026-12-31.uk.md"
    for old, new in (("to 2.1 |", "to 2.0 |"), ("notice) [B1]", "notice) [A1]")):
        path.write_text(UK.replace(old, new), "utf-8")
        with pytest.raises(SystemExit, match="differ in marks or versions"):
            bulletin.load("2026-12-31", issued)


def test_no_issue_if_the_bulletin_takes_its_place(tmp_path):
    for text, want in (("", True), ("draft: issue", True), ("draft: none", False)):
        (tmp_path / "my_settings.yaml").write_text(text)
        assert cleanup.wants_issue(tmp_path) == want
    (tmp_path / "my_settings.yaml").write_text("draft: sometimes")
    with pytest.raises(SystemExit, match="draft"):
        cleanup.wants_issue(tmp_path)


def test_a_correction_has_a_line_for_each_product():
    b = bulletin.parse("# T, 1.1.2027\n\n**Уточнено 01.01.2027:** нова версія. **Acme:** оновіть `anacron-*`. **Other:** нічого.\n\n## Головне\n\nТекст.\n")
    fixes = bulletin.render(b, lambda key, **_values: key)["fixes"]
    assert re.findall(r'<span class="line">(.*?)</span>', fixes) == ["Нова версія.", "<b>Acme:</b> оновіть <code>anacron-*</code>.", "<b>Other:</b> нічого."]
