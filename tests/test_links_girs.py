import csv
import io
import re
from datetime import timedelta

import httpx
import pytest

import yaml

from cti import brief, girs, landscape, language, pipeline, relations, topics
from cti.fetch import make_client
from test_landscape import CERT, Archive, land, run, store  # noqa: F401
from test_run import NOW, SOURCES, day, feed
from test_topics import BODY


@pytest.fixture
def links():
    return relations.Links(topics.Rules(topics.parse_misp(BODY), *topics.load_rules()))


@pytest.mark.parametrize("text, pairs", [
    ("UAC-0099 handed over its access to Turla in May.", [("Turla", "UAC-0099")]),
    ("Кластер UAC-0888 може бути пов'язаний з UAC-0777.", [("UAC-0777", "UAC-0888")]),
    ("ESET saw APT28 and Turla share infrastructure. Shares infrastructure: APT28, Turla.", [("APT28", "Turla")]),
    ("UAC-0099 handed over access to Sandworm.", []),                       # known already
    ("UAC-0247 було об'єднано з UAC-0244.", []),                            # one group under two numbers
    ("UAC-0145 є субкластером UAC-0002.", []),
    ("Sandworm hit Poland. APT28 collaborated with nobody.", []),          # not in one sentence
    ("APT28 and Turla are active this year.", []),                         # named together, but no link claimed
    ("Overlaps are common among APT28, Turla, Sandworm and Callisto.", [])])   # an overview
def test_possible_links(links, text, pairs):
    assert [(a, b) for a, b, _ in links.possible(text)] == pairs


def test_a_rejected_link_stays_away(tmp_path):
    (tmp_path / "my_relations.yaml").write_text("- {from: UAC-0888, link: none, to: UAC-0777}")
    links = relations.Links(topics.Rules([], [], []), tmp_path)
    assert links.possible("UAC-0888 overlaps with UAC-0777.") == [] and links.shown == []
    for bad in ("- {from: A, to: B, link: married to}", "- {from: A, to: B, link: part of}", "- {from: A, to: B, link: part of, by: X, date: soon, url: 'https://x.test'}", "a: b", "- {"):
        (tmp_path / "my_relations.yaml").write_text(bad)
        with pytest.raises(SystemExit):
            relations.load(tmp_path)


def test_your_entry_changes_a_shared_link(tmp_path):
    (tmp_path / "relations.yaml").write_text("\n".join(f"- {{from: {a}, link: overlaps with, to: B1, sure: low, by: X, date: 2026, url: 'https://x.test/{a}'}}" for a in ("A1", "A2", "A3")))
    (tmp_path / "my_relations.yaml").write_text("- {from: A1, to: B1, rating: C3, reviewed: 2026-12-26}\n- {from: A2, link: none, to: B1}")
    links = relations.Links(topics.Rules([], [], []), tmp_path)
    assert {r["from"]: (r["rating"], r["url"], r["reviewed"]) for r in links.shown} == {"A1": ("C3", "https://x.test/A1", "2026-12-26"), "A3": ("F4", "https://x.test/A3", "")}
    released = links.sheet(True)
    assert "A1" in released and "A3" not in released and "A3" in links.sheet()


def test_the_shipped_links(links):
    rows = list(csv.DictReader(io.StringIO(links.sheet().lstrip("\ufeff"))))
    assert len(rows) == len(links.shown) >= 28 and all(r["url"].startswith("https://") and r["source"] for r in rows)
    page = links.page([], str)
    assert "| UAC-0099 | passes access to | Sandworm | B2 | [ESET, 2026-10-22]" in page and "Possible links" not in page


# ---------- requirements ----------

@pytest.mark.parametrize("title, text, section, ukraine, extra, expected", [
    ("APT28 uses a webmail flaw CVE-2026-1 against Ukrainian ministries", "", "research", True, {}, "GIR-1"),       # Ukraine wins over the flaw
    ("CVE-2026-1 in webmail is exploited", "", "news", False, {}, "GIR-3"),
    ("CVE-2026-1 Acme VPN", "", "kev", False, {}, "GIR-3"),
    ("Worm in npm packages", "A supply chain attack", "research", False, {}, "GIR-2"),
    ("New infostealer sold on forums", "", "news", False, {}, "GIR-2"),
    ("A look at a loader", "x", "research", False, {"iocs": 12}, "GIR-2"),
    ("Company appoints a new CISO", "", "news", False, {}, "")])
def test_the_first_yes_wins(title, text, section, ukraine, extra, expected):
    assert girs.Requirements().assign(title, text, section, ukraine, **extra) == expected


def test_your_products_and_wording(tmp_path):
    (tmp_path / "girs.yaml").write_text((girs.CONTENT / "girs.yaml").read_text("utf-8"), "utf-8")
    (tmp_path / "my_girs.yaml").write_text("products: [Exchange]\ngirs: [{id: GIR-1, question: \"Who attacks us?\"}]")
    needs = girs.Requirements(tmp_path)
    assert needs.girs[0]["question"] == "Who attacks us?" and needs.girs[0]["parts"]
    assert needs.assign("Exchange flaw CVE-2026-1", "", "news", False) == "GIR-3"
    assert needs.assign("CVE-2026-2 Acme VPN", "", "kev", False) == ""
    assert needs.assign("Zero-day in Acme VPN used by ransomware gang", "", "news", False) == "GIR-2"
    for bad in ("girs: [{id: GIR-9}]", "product: [x]", "products: [1]", "- x", "{"):
        (tmp_path / "my_girs.yaml").write_text(bad)
        with pytest.raises(SystemExit):
            girs.load(tmp_path)


def test_links_and_requirements_in_a_real_run(store, monkeypatch):  # noqa: F811
    from cti import __main__ as cli
    web = Archive()
    for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "GITHUB_ACTIONS", "GITHUB_STEP_SUMMARY"):
        monkeypatch.delenv(name, raising=False)

    def publish(now):
        run_id = run(store, web, now)
        with make_client(httpx.MockTransport(web)) as client:
            cli.publish_brief(store, client, SOURCES + [CERT], run_id)
        return [store.get(f"brief/{run_id}.{part}.md").decode() for part in ("en", "uk", "check")]

    publish(NOW)
    web.pages["https://blog.test/feed"] = feed(("Turla targets Ukrainian ministries", "https://blog.test/t", day(0), "x"))
    web.pages["https://blog.test/t"] = "<article><p>APT28 handed over its access to Turla. It exploited CVE-2026-1111 with the NEWTOAD backdoor.</p></article>"
    text, uk, check = publish(NOW + timedelta(days=1))
    assert "APT28 and Turla: " in check and "APT28 and Turla: " not in text        # a guess is for you, not for readers
    first, second = text.split("## GIR-3")
    assert "Turla targets Ukrainian ministries" in first and "CVE-2026-1111" in second.split("EEI-3.3")[1] and "Spearphishing Link (T1566.002): " in first
    assert "Атаки на Україну" in uk and "ФСБ, Центр 16" in uk
    assert "Possible links to check" in store.get(landscape.PAGE).decode() and store.get(relations.TABLE)
    rows = {i["title"]: i["gir"] for i in pipeline.read_tables(store, "items")}
    assert rows["Turla targets Ukrainian ministries"] == "GIR-1" and rows["Acme VPN RCE"] == "GIR-3"


def test_ratings(tmp_path):
    (tmp_path / "sources.yaml").write_text("- {id: cert_ua, grade: A}\n- {id: eset, grade: B}")
    (tmp_path / "my_sources.yaml").write_text("- {id: eset, grade: C}")
    link = "from: X, link: part of, to: Y, date: 2026, url: 'https://x.test'"
    (tmp_path / "relations.yaml").write_text(f"""
- {{{link}, by: CERT-UA, sure: medium}}
- {{{link}, by: ESET}}
- {{{link}, by: Some Blog, sure: low}}
- {{{link}, by: Some Blog, grade: B, confirmed: 'https://y.test'}}
- {{{link}, by: CERT-UA, rating: C5}}""")
    assert [r["rating"] for r in relations.load(tmp_path)] == ["A3", "C2", "F4", "B1", "C5"]
    (tmp_path / "sources.yaml").write_text("- {id: unit42, grade: B, hosts: [unit42.test]}\n- {id: m_vendor, grade: B, section: social, hosts: [social.test]}")
    for by, url, rating in (("Unit 42", "https://x.test", "B2"), ("Palo Alto Networks", "https://www.unit42.test/r", "B2"),     # by name, by site
                            ("Someone", "https://social.test/@someone/1", "F2"), ("Someone", "https://notunit42.test/r", "F2")):
        (tmp_path / "relations.yaml").write_text(f"- {{from: X, link: part of, to: Y, date: 2026, by: {by}, url: '{url}'}}")
        assert relations.load(tmp_path)[0]["rating"] == rating, by
    for bad in ("rating: B7", "rating: 2", "grade: G", "confirmed: soon"):
        (tmp_path / "relations.yaml").write_text(f"- {{{link}, by: ESET, {bad}}}")
        with pytest.raises(SystemExit):
            relations.load(tmp_path)


def test_every_shipped_phrase_has_ukrainian_wording(tmp_path):
    uk = language.load("uk")
    read = lambda name: yaml.safe_load((girs.CONTENT / name).read_text("utf-8"))
    phrases = {g[k] for g in read("girs.yaml") for k in ("name", "question", "test")} | {p["question"] for g in read("girs.yaml") for p in g["parts"]}
    phrases |= {c["name"] for c in read("products.yaml")} | {"Your own products"}
    phrases |= {g["decision"] for g in read("girs.yaml")} | {"Helps you decide"}
    phrases |= {p["answer"].partition(": ")[2] for g in read("girs.yaml") for p in g["parts"] if ": " in p["answer"]}
    phrases |= {g["service"] for g in read("landscape.yaml")["groups"] if g.get("service")} | {r["note"] for r in read("relations.yaml") if r.get("note")} | {t["topic"] for t in read("topics.yaml")}
    source = (girs.CONTENT.parent / "cti" / "brief.py").read_text("utf-8")
    phrases |= set(re.findall(r'\b_\("([^"]+)"\)', source)) | set(re.findall(r'_now, "([^"]+)"\)|year, "([^"]+)"\)', source)[0][:1])
    missing = sorted(p for p in phrases if uk(p) == p)
    assert not missing and len(phrases) > 60
    for english, ukrainian in read("uk.yaml").items():
        assert set(re.findall(r"{\w+}", english)) == set(re.findall(r"{\w+}", ukrainian)), english
    assert language.load("en")("Other reports") == "Other reports"
    (tmp_path / "uk.yaml").write_text("- a")
    with pytest.raises(SystemExit):
        language.load("uk", tmp_path)


@pytest.mark.parametrize("text, found", [
    ("A proof-of-concept is online", True), ("Researchers released a PoC", True), ("Exploit code is now public for the flaw", True), ("Опубліковано публічний експлойт", True),
    ("There is no public exploit yet", False), ("Attackers exploit public servers", False), ("Epoch time overflow", False)])
def test_public_exploits(text, found):
    assert bool(girs.EXPLOIT.search(text)) == found


def test_a_public_exploit_and_the_decision_are_in_the_brief(store, monkeypatch):  # noqa: F811
    item = {"section": "research", "gir": "GIR-3", "title": "Acme VPN flaw CVE-2026-1", "summary": "A proof of concept is online.", "published_at": NOW, "kev_cves": [], "cves": ["CVE-2026-1"],
            "ioc_count": 0, "epss_max": 0.02, "topics": [], "source_id": "blog", "kev_due": None, "ttps": [], "groups": []}
    quiet = {**item, "title": "Other flaw CVE-2026-2", "summary": ""}
    items = {n: {**i, "item_id": n, "url": f"https://u.test/{n}"} for n, i in (("a", item), ("b", quiet))}
    monkeypatch.setattr(brief, "week", lambda *a: (NOW, "", items))
    for lang, tag, helps in (("en", "mentions a public exploit", "Helps you decide: What to update first"), ("uk", "згадано публічний експлойт", "Допомагає вирішити: Що оновити насамперед")):
        sections = brief.build(store, {}, "r", girs.Requirements(), lang)["sections"]
        _name, intro, parts = sections[2]
        answer = next(lines for question, lines in parts if question.startswith("EEI-3.2"))
        assert helps in intro and [url for _t, url in answer] == ["https://u.test/a"] and tag in answer[0][0]


def test_important_reports_outside_the_requirements(store, monkeypatch):  # noqa: F811
    row = {"section": "news", "gir": "", "item_id": "x", "title": "t", "url": "https://u.test", "published_at": NOW, "topics": ["Ukraine"], "kev_cves": []}
    state = {"last_brief": "20261217T051700Z", "seen": {}, "health": {}}
    for rows, asked in (([row] * 3, True), ([row] * 2, False), ([{**row, "topics": []}] * 9, False)):
        monkeypatch.setattr(brief, "read_tables", lambda s, name, after="", rows=rows: rows if name == "items" else [])
        assert ("Is a requirement missing?" in dict(brief.to_check(store, state, [], "20261224T051700Z", girs.Requirements()))) == asked


def test_a_silent_requirement_is_pointed_out(store, monkeypatch):  # noqa: F811
    old = {"section": "news", "gir": "GIR-1", "item_id": "x", "title": "t", "url": "https://u.test", "published_at": NOW}
    monkeypatch.setattr(brief, "read_tables", lambda s, name, after="": [old] if name == "items" else [])
    check = dict(brief.to_check(store, {"last_brief": "20261217T051700Z", "seen": {}, "health": {}}, [], "20261224T051700Z", girs.Requirements()))
    assert [t[:5] for t, _ in check["Requirements without reports"]] == ["GIR-2", "GIR-3"]


@pytest.mark.parametrize("title, category", [
    ("WinRAR Path Traversal", "Everyday programs"), ("Fortinet FortiMail Path Traversal", "Mail servers"), ("Fortinet FortiWeb Path Traversal", "Network devices"),
    ("Apple iOS and iPadOS SQL Injection", "Operating systems"), ("Cisco IOS Cross-Site Request Forgery", "Network devices"), ("Joomla Content Editor flaw", "Websites and their components"),
    ("Quantum CatDV Server Missing Authentication", ""), ("Hackers exploit Coinbase deposit bug", ""), ("VMware vCenter Server Improper Authentication", "Virtualisation, backup, file and print servers"),
    ("MongoDB Ops Manager password reset flaw", "Databases"), ("Trellix HX flaw", "Security systems"), ("ESET finds a flaw in WinRAR", "Everyday programs"),       # a vendor that wrote the report is not the product
    ("ConnectWise ScreenConnect Path Traversal", "Remote support and administration"), ("Mitel MiCollab SQL Injection", "Office telephony"), ("PaperCut NG, MF servers targeted", "Virtualisation, backup, file and print servers")])
def test_watched_products(title, category):
    assert girs.Requirements().product(title) == category


def test_switching_categories(tmp_path):
    for name in ("girs.yaml", "products.yaml"):
        (tmp_path / name).write_text((girs.CONTENT / name).read_text("utf-8"), "utf-8")
    (tmp_path / "my_girs.yaml").write_text("categories: {phones: true, apps: false}\nproducts: [catdv]")
    needs = girs.Requirements(tmp_path)
    assert [needs.product(t) for t in ("Mitel MiCollab flaw", "WinRAR flaw", "Quantum CatDV flaw")] == ["Office telephony", "", "Your own products"]
    for bad in ("categories: {cars: true}", "categories: [servers]", "categories: {servers: maybe}"):
        (tmp_path / "my_girs.yaml").write_text(bad)
        with pytest.raises(SystemExit):
            girs.load(tmp_path)
    (tmp_path / "products.yaml").write_text("- {key: a, name: A, words: []}\n- {key: b, name: B}")
    with pytest.raises(SystemExit):
        girs.load(tmp_path)


def test_flaws_outside_the_list_are_named_in_one_line(store, monkeypatch):  # noqa: F811
    base = {"summary": "", "published_at": NOW, "kev_cves": [], "ioc_count": 0, "epss_max": None, "topics": [], "source_id": "blog", "kev_due": None, "ttps": [], "groups": []}
    kev = lambda title, gir: {**base, "section": "kev", "gir": gir, "title": title, "cves": ["CVE-2026-1"], "kev_cves": ["CVE-2026-1"], "kev_due": "2026-12-27"}
    made = [kev("Linux Kernel Race Condition", "GIR-3"), kev("Roundcube Webmail XSS", "GIR-3"), kev("Quantum CatDV Injection", ""), {**base, "section": "research", "gir": "", "title": "Acme CRM flaw CVE-2026-9", "cves": []}]
    items = {str(n): {**i, "item_id": str(n), "url": f"https://u.test/{n}"} for n, i in enumerate(made)}
    monkeypatch.setattr(brief, "week", lambda *a: (NOW, "", items))
    sections = brief.build(store, {}, "r", girs.Requirements())["sections"]
    lines = next(found for question, found in sections[2][2] if question.startswith("EEI-3.1"))
    assert [t.split(":")[0] for t, _u in lines] == ["Mail servers", "Operating systems", "Also exploited, but outside the products we watch"] and "Quantum CatDV Injection" in lines[2][0]
    assert ("Other reports on flaws in products we don't watch: 1", None) in sections[2][2][-1][1]
    assert not any(name == "Outside the requirements" for name, *_ in sections)


@pytest.mark.parametrize("title, expected", [
    ("Hackers signed in to Microsoft Tenants using app secrets", "GIR-2"), ("Attackers use stolen credentials to access Microsoft 365", "GIR-2"), ("GitHub tokens stolen from build servers", "GIR-2"),
    ("GitHub adds a dark theme", ""), ("Critical flaw in GitHub Enterprise Server", "GIR-3"), ("Microsoft warns of unpatched SMB flaw in Windows 11", "GIR-3"), ("Vulnérabilité dans Cisco ASA et FTD", "GIR-3")])
def test_shared_services_and_flaws(title, expected):
    assert girs.Requirements().assign(title, "", "news", False) == expected


def test_shared_services_have_their_own_answer(store, monkeypatch):  # noqa: F811
    base = {"section": "research", "gir": "GIR-2", "summary": "", "published_at": NOW, "kev_cves": [], "cves": [], "ioc_count": 0, "epss_max": None, "topics": [], "source_id": "blog", "kev_due": None, "ttps": [], "groups": []}
    items = {str(n): {**base, "item_id": str(n), "url": f"https://u.test/{n}", "title": t} for n, t in enumerate(("Phishing kit takes over Microsoft 365 accounts", "Ransomware hits a city"))}
    monkeypatch.setattr(brief, "week", lambda *a: (NOW, "", items))
    parts = {q.split(".")[0] + q[6:7]: [u for _t, u in lines] for q, lines in brief.build(store, {}, "r", girs.Requirements())["sections"][1][2]}
    assert parts["EEI-24"] == ["https://u.test/0"] and parts["EEI-23"] == ["https://u.test/1"]


def test_the_requirements_fit_any_organisation():
    text = (girs.CONTENT / "girs.yaml").read_text("utf-8").casefold()
    assert not any(word in text for word in ("military", "army", "defence sector", "our organisation"))
