"""The knowledge base and the guide: names, tools, ways in, detection rules, and what a reader's choice puts first."""
import json
import re
import shutil
from datetime import datetime, timedelta, timezone

import pytest
import yaml

from cti import brief, content, girs, knowledge, landscape, pipeline, site, team, topics
from cti.store import LocalStore

NOW = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)
RULE = lambda title, level="high", tags=("attack.t1566.001",), **meta: {"value": title, "meta": {"level": level, "author": "A. Author", "tags": list(tags), "creation_date": "2024-01-01", "logsource.product": "windows",
                                       "logsource.category": "No established category", "refs": ["https://blog.example/x", f"https://github.com/SigmaHQ/sigma/tree/master/rules/{title.replace(' ', '_')}.yml"], **meta}}
LIST = lambda *more: json.dumps({"values": [*more, *(RULE(f"Filler {n}", tags=("attack.t1601",)) for n in range(knowledge.MIN_RULES))]}).encode()


def test_only_links_to_rules_are_kept():
    rows = knowledge.parse_rules(LIST(RULE("Suspicious <b>Cobalt Strike</b> Pipe", tags=("attack.execution", "attack.t1059.001", "cve.2021-1")), RULE("Quiet", "low"), RULE("No link", refs=["https://blog.example/x"])))
    assert rows[0] == {"title": "Suspicious <b>Cobalt Strike</b> Pipe", "level": "high", "author": "A. Author", "url": rows[0]["url"], "log": "windows", "made": "2024-01-01", "ttps": ["T1059.001"]}
    assert not {"Quiet", "No link"} & {r["title"] for r in rows}
    for bad in (b'{"values": []}', b'{"x": 1}', b"[]", b'{"values": [1]}'):
        with pytest.raises(ValueError):
            knowledge.parse_rules(bad)


def test_a_tool_is_found_however_it_is_written(tmp_path):
    store = LocalStore(tmp_path)
    store.put(knowledge.KEY, json.dumps(knowledge.parse_rules(LIST(RULE("CobaltStrike Pipe"), RULE("Cobalt-Strike Beacon", "medium"), RULE("Mail", "critical"), RULE("Mail, less sure", "medium")))).encode())
    base = knowledge.Base(store, team.Techniques())
    assert [r["title"] for r in base.by_tool["Cobalt Strike"]] == ["CobaltStrike Pipe", "Cobalt-Strike Beacon"]
    assert [r["title"] for r, _t, _w in base.shown()] == ["Mail", "CobaltStrike Pipe", "Cobalt-Strike Beacon"]        # by level; medium only if it names a tool
    store.put(knowledge.KEY, b"{broken")
    assert knowledge.Base(store, team.Techniques()).shown() == []


def test_the_shipped_base():
    ways, (kinds, tools), techniques = knowledge.load_ways(), knowledge.load_tools(), team.Techniques()
    groups = landscape.load_config()[1].values()
    assert {w for g in groups for w in g.get("ways") or []} <= {w["key"] for w in ways} and {"in", "after"} == {w["stage"] for w in ways}
    assert not [g["name"] for g in groups if g.get("ways") and not g.get("path")]           # a way rests on the sourced description
    assert {w["use"] for w in ways if w.get("use")} <= set(girs.Requirements().keys)
    assert set(techniques.hunt) == set(techniques.names) and all(re.fullmatch(r"DET\d{4}", h) for h in techniques.hunt.values())
    assert set(knowledge.SECTORS) == set(landscape.load_config()[6]) - {"any"}
    names = [n.casefold() for t in tools for n in (t["name"], *t["also"])]
    assert len(names) - len(set(names)) == sum(n.casefold() == t["name"].casefold() for t in tools for n in t["also"]) and {t["kind"] for t in tools} == set(kinds)
    assert {"Cobalt Strike", "ARTEX"} <= {t["name"] for t in tools}


@pytest.mark.parametrize("name, text, why", [("ways.yaml", "- {key: x}", "an entry needs"), ("ways.yaml", "a: 1", "wrong form"), ("tools.yaml", "kinds: {a: {en: A, uk: A}}\ntools: [{name: X, kind: b, what: {en: x, uk: x}, url: 'https://x.example', by: X}]", "a kind from the list"),
                                             ("tools.yaml", "kinds: {a: {en: A}}\ntools: []", "both languages")])
def test_mistakes_are_explained(tmp_path, name, text, why):
    (tmp_path / name).write_text(text, "utf-8")
    with pytest.raises(SystemExit, match=why):
        knowledge.load_ways(tmp_path) if name == "ways.yaml" else knowledge.load_tools(tmp_path)


def test_ordinary_words_are_not_tools():
    land = landscape.Landscape(topics.Rules([], *topics.load_rules()))
    found = land.tools_in("Havoc in Kyiv", "Sandworm deployed the Sliver framework and PsExec. A Mythic day.", False)
    assert "Sliver" in found and "PsExec" in found and not {"Havoc", "Mythic"} & set(found)


@pytest.mark.parametrize("title, text, want", [("Phishing against Ukrainian banks", "", ["finance"]), ("Нові атаки", "Атаки на енергетичні компанії та лікарні", ["health", "critical"]),
                                               ("WinRAR flaw", "A flaw in an archiver", []), ("Long", "x" * 1600 + " hospital", []), ("River banked", "The bankrupt bankroll", [])])
def test_which_field_a_report_speaks_of(title, text, want):
    assert knowledge.sectors_in(title, text) == want


def test_names_from_everywhere(tmp_path):
    store = LocalStore(tmp_path)
    store.put(topics.KEY, json.dumps([{"name": "Sandworm", "also": ["ELECTRUM", "UAC-0113"], "country": "RU"}, {"name": "COZY BEAR", "also": ["APT29", "Nobelium"], "country": "RU"}, {"name": "Far Panda", "also": ["TA1"], "country": "CN"}]).encode())
    names = {g["name"]: g for g in topics.directory(store, more=[("Gorbag", []), ("UAC-0002", ["UAC-0082"])])}
    assert {"ELECTRUM", "Sandworm Team", "UAC-0002"} <= set(names["Sandworm"]["also"]) and names["Sandworm"]["country"] == "RU"
    assert "Nobelium" in names["APT29"]["also"] and "Nobelium" not in names["COZY BEAR"]["also"]
    assert names["Far Panda"] == {"name": "Far Panda", "also": ["TA1"], "country": "CN", "own": False} and "Gorbag" in names and "UAC-0002" not in names


# ---------- the pages ----------

@pytest.fixture
def full(tmp_path):
    store = LocalStore(tmp_path / "data", True)
    store.put(topics.KEY, json.dumps([{"name": "Far Panda", "also": ["TA1"], "country": "CN"}]).encode())
    store.put(knowledge.KEY, json.dumps(knowledge.parse_rules(LIST(RULE("PsExec <script>alert(1)</script>"), RULE("Mail", author="=cmd()")))).encode())
    folder = tmp_path / "content"
    shutil.copytree(content.CONTENT, folder, ignore=shutil.ignore_patterns("bulletins"))
    return store, folder


def build(store, folder, preview=False):
    return site.Site(store, topics.load(store, folder), NOW, preview, folder).files()


def test_nothing_unapproved_gets_to_the_guide(full):
    store, folder = full
    mine = folder / "my_landscape.yaml"
    mine.write_text("groups:\n  - {name: UAC-0050, reviewed: 2026-12-27}\n", "utf-8")
    pages = build(store, folder)
    assert not {"names.html", "tools.html", "watch.html"} & set(pages) and "start.html" in pages
    start = pages["start.html"]
    assert "UAC-0050" in start and "Sandworm" not in start and 'id="toolset"' not in start and yaml.safe_load((folder / "ways.yaml").read_text("utf-8"))[0]["signs"]["uk"] not in start
    (folder / "my_site.yaml").write_text("pages: {watch: 2026-12-27, tools: 2026-12-27}", "utf-8")
    pages = build(store, folder)
    assert "names.html" not in pages and 'id="toolset"' in pages["start.html"] and "Sandworm" not in pages["start.html"] + pages["tools.html"]
    assert "UAC-0050" in pages["tools.html"] and pages["watch.html"].count("<tr data-family") == 2


def test_other_peoples_words_stay_text(full):
    page = build(*full, True)["watch.html"]
    assert "<script>alert" not in page and "PsExec &lt;script&gt;" in page


def test_the_guide_in_both_languages(full):
    pages = build(*full, True)
    uk, en = pages["start.html"], pages["en/start.html"]
    assert uk.count('class="card') == en.count('class="card') > 15 and uk.count("<tr data-name") == en.count("<tr data-name") > 20 and uk.count('type="checkbox"') == en.count('type="checkbox"') > 18
    assert not re.search(r"[\u0400-\u04ff]", re.sub(r'<ul class="lines" data-rank.*?</ul>|<script type="application/json".*?</script>|title="[^"]*"|УКР', "", en, flags=re.S))       # titles of reports, and what they say, stay as they are
    assert 'class="tabs' in pages["names.html"] and 'class="tabs' not in uk


def test_a_report_carries_its_field_to_the_site(full):
    """From a row of the links table to the mark that sorts it."""
    store, folder = full
    store.put("brief/20261224T120000Z.en.md", b"# Weekly brief, a to b\n\n## GIR-3: Flaws\n\n**Q**\n\n- CVE-2026-1 FortiGate flaw [open](https://x.example/fw)\n- Clinic hit [open](https://x.example/clinic)\n")
    store.put("brief/20261224T120000Z.uk.md", store.get("brief/20261224T120000Z.en.md"))
    store.put(brief.LINKS, b"brief,requirement,published,source,title,url,sectors\n2026-12-24,GIR-2,2026-12-23,x,Clinic hit,https://x.example/clinic,health it\n2026-12-24,GIR-3,2025-01-01,x,Old,https://x.example/old,finance\n")
    pages = build(store, folder, True)
    assert 'data-own="health it"><a href="https://x.example/clinic"' in pages["brief-2026-12-24.html"] and 'data-use="edge"><a href="https://x.example/fw"' in pages["brief-2026-12-24.html"]
    last = pages["start.html"].split('id="s4"')[1]
    assert "x.example/clinic" in last and "x.example/old" not in last and "x.example/old" in pages["archive.html"]
    store.put(brief.LINKS, b"brief,requirement,published,source,title,url\n2026-12-24,GIR-2,2026-12-23,x,Hospital hit,https://x.example/clinic\n")      # stored before the column existed
    assert 'data-own="health"' in build(store, folder, True)["archive.html"]


def test_the_archive_is_read_again_for_new_facts(tmp_path):
    """Reports stored before the program looked for fields get them, without being taken for new ones."""
    old = {"id": "5", "date": "2026-01-02", "title": "t", "url": "https://cert.gov.ua/article/5", "run": "", "facts": {"line": {}, "read": None, "techniques": {}, "people": False, "cves": [], "possible": []}}
    store = LocalStore(tmp_path, True)
    store.put(team.KEY, json.dumps(old).encode())
    state = {content.PLACE.folder: {"page": 9, "done": True, "missed": []}}
    calls = []

    class Down(Exception):
        pass

    def client(*a, **k):
        calls.append(a)
        raise team.FetchError("down")
    keep, team.fetch = team.fetch, client
    try:
        team.read_archive(store, state, None, lambda s: None, "r", NOW, lambda r: r)
    finally:
        team.fetch = keep
    at = state[content.PLACE.folder]
    assert at["page"] == 0 and not at["done"] and at["facts"] == team.FACTS and at["have"] == 0 and calls


def test_unwatched_products_leave_the_brief_at_once(tmp_path):
    """Which products count is a setting; a flaw stored under an older one is judged again."""
    store, run = LocalStore(tmp_path), "20261227T120000Z"
    row = lambda n, title: {**{f.name: None for f in pipeline.ITEMS}, "item_id": f"kev:{n}", "run_id": run, "source_id": "cisa_kev", "section": "kev", "title": title, "url": f"https://x.example/{n}", "summary": "", "cves": [f"CVE-2026-{n}"],
                            "kev_cves": [], "ttps": [], "uacs": [], "groups": [], "topics": [], "ioc_count": 0, "gir": "GIR-3", "published_at": NOW - timedelta(days=1), "kev_due": "2026-12-30"}
    pipeline._save_table(store, "items", run, [row(1, "Quantum CatDV Server Flaw"), row(2, "Fortinet FortiOS Flaw")], pipeline.ITEMS)
    text = brief.to_markdown(brief.build(store, {}, run, girs.Requirements()))
    assert "x.example/2" in text and "x.example/1)" not in text and "outside the products we watch" in text and "Quantum CatDV" in text


def test_a_way_nobody_described_stops_the_check():
    knowledge.check([{"name": "X", "ways": ["mail_file"]}, {"name": "Y"}])
    with pytest.raises(SystemExit, match="X has ways .* teleport"):
        knowledge.check([{"name": "X", "ways": ["teleport"]}])


def test_the_plan_is_sourced_and_leaves_no_way_out():
    steps, ways = knowledge.load_measures(), {w["key"] for w in knowledge.load_ways()}
    assert {w for m in steps for w in m["ways"]} == ways and len({m["key"] for m in steps}) == len(steps)
    assert sum(bool(m["attack"]) for m in steps) >= len(steps) - 2 and sum(m["cost"] == "time" for m in steps) > len(steps) * 2 / 3
    basics = [m for m in steps if m.get("basic")]
    assert steps[:5] == basics and {"mfa", "updates", "backup", "people"} < {m["key"] for m in basics} and all(m["more"] for m in basics)          # each with a source besides ATT&CK
    assert not any(m.get("counts", True) for m in steps if m["key"] in ("people", "after", "backup"))       # training and backups stop no attack
    assert {u for m in steps for u in m.get("use") or []} <= set(girs.Requirements().keys)


def test_the_plan_waits_for_its_own_approval(full):
    store, folder = full
    (folder / "my_landscape.yaml").write_text("groups:\n  - {name: UAC-0050, reviewed: 2026-12-27}\n", "utf-8")
    (folder / "my_site.yaml").write_text("pages: {watch: 2026-12-27}", "utf-8")
    assert 'id="plan"' not in build(store, folder)["start.html"]
    (folder / "my_site.yaml").write_text("pages: {watch: 2026-12-27, plan: 2026-12-27}", "utf-8")
    page = build(store, folder)["start.html"]
    assert page.count('id="plan"') == 1 and "attack.mitre.org/mitigations/M1032/" in page and page.index("M1053") < page.index('id="plan-you"') < page.index("M1037")


@pytest.mark.parametrize("change, why", [({"cost": "much"}, "a step needs"), ({"ways": ["teleport"]}, "teleport"), ({"attack": ["T1566"]}, "a step needs"), ({"name": {"en": "X"}}, "a step needs")])
def test_mistakes_in_a_step_are_explained(tmp_path, change, why):
    shutil.copy(content.CONTENT / "ways.yaml", tmp_path)
    (tmp_path / "measures.yaml").write_text(yaml.safe_dump([{**knowledge.load_measures()[1], **change}], allow_unicode=True), "utf-8")
    with pytest.raises(SystemExit, match=why):
        knowledge.load_measures(tmp_path)


def test_a_field_that_a_report_only_mentions_is_not_named_as_a_victim(full):
    """A letter "from the bank" to state bodies is no news for banks."""
    store, folder = full
    rows = build.__globals__["site"].Site(store, topics.load(store), datetime(2026, 12, 27, tzinfo=timezone.utc), True, folder=folder)
    rows.mine = [{"url": "https://x.example/a", "date": "2026-12-20", "title": "", "source": "S", "run": "", "groups": [], "sectors": ["state", "finance"], "victims": {"state": "It hit ministries."}}]
    rows._covered(set(), [])
    assert rows.speaks["https://x.example/a"][0] == {"state"}
