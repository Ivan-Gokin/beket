"""The history of techniques: one row for a group, a technique and a report, never lost and always with a link."""
import json
import re
import shutil
from datetime import datetime, timezone

import pytest

from cti import content, site, team, topics, ttps
from cti.store import LocalStore

ATTACK = ttps.Attack()


def row(url, groups, found, day="2026-05-01"):
    return {"date": day, "groups": groups, "source": "S", "title": "=T", "url": url, "ttps": found}


def test_every_row_has_its_report():
    rows = ttps.evidence([row("https://x.example/1", ["A"], {"T1059.001": "PowerShell", "T1566.001": "", "T9999": ""}), row("https://x.example/2", ["A", "B"], {"T1059.001": "x"}), row("https://x.example/3", [], {"T1059.001": "x"})], ATTACK, "2026-12-27")
    assert [(r["technique"], r["how"], r["words"], r["url"]) for r in rows] == [("T1059.001", "found by words", "PowerShell", "https://x.example/1"), ("T1566.001", "stated in the report", "", "https://x.example/1")]
    assert rows[0]["name"] == "Command and Scripting Interpreter: PowerShell" and rows[0]["tactic"] == "execution"


def test_history_is_kept_and_corrected(tmp_path):
    store = LocalStore(tmp_path)
    ttps.update(store, [row("https://x.example/1", ["A"], {"T1059.001": "p", "T1204.002": "f"}), row("https://x.example/2", ["A"], {"T1204.002": "f"})], ATTACK, "2026-01-01")
    out = ttps.update(store, [row("https://x.example/1", ["A"], {"T1059.001": "p2", "T1105": "d"})], ATTACK, "2026-06-01")        # report 2 is no longer known; the rules now read report 1 otherwise
    assert [(r["technique"], r["words"], r["url"][-1], r["recorded"]) for r in out] == [("T1059.001", "p2", "1", "2026-01-01"), ("T1105", "d", "1", "2026-06-01"), ("T1204.002", "f", "2", "2026-01-01")]
    assert ttps.saved(store) == out and out[0]["title"] == "=T" and b"'=T" in store.get(ttps.KEY)          # safe in a spreadsheet, whole for us
    before = store.get(ttps.KEY)
    ttps.update(store, [], ATTACK, "2027-01-01")
    assert store.get(ttps.KEY) == before


def test_what_the_national_team_wrote():
    line = {"ttp_evidence": 'T1189: "watering hole; site"; T1059.001: "PowerShell"', "ttps_stated": "T1059.001; T1105"}
    assert ttps.of_line(line) == {"T1189": "watering hole; site", "T1059.001": "", "T1105": ""} and ttps.of_line({}) == {}


def test_a_vendors_table_counts_as_stated():
    found = ttps.of_text("Report", "They sent an attachment and ran powershell.exe.\nT1566.001 Phishing\nT1021.004 SSH", team.Techniques())
    assert found["T1566.001"] == "" == found["T1021.004"] and found["T1059.001"]


def test_the_attack_list_covers_our_rules():
    rules = team.Techniques()
    assert set(rules.names) <= set(ATTACK.techniques) and len(ATTACK.techniques) > 600 and all(set(n) == {"en", "uk"} for n in ATTACK.tactics.values())
    assert all(ATTACK.techniques[t]["name"] == n for t, n in rules.names.items())


@pytest.fixture
def made(tmp_path):
    store, folder = LocalStore(tmp_path / "data", True), tmp_path / "content"
    shutil.copytree(content.CONTENT, folder, ignore=shutil.ignore_patterns("bulletins"))
    ttps.update(store, [{**row("https://x.example/1", ["UAC-0050"], {"T1566.001": "</script><b>"}), "title": "A <report>"}, row("https://x.example/2", ["Sandworm"], {"T1485": ""})], ATTACK, "2026-05-02")
    (folder / "my_landscape.yaml").write_text("groups:\n  - {name: UAC-0050, reviewed: 2026-12-27}\n", "utf-8")
    return store, folder, lambda **more: site.Site(store, topics.load(store, folder), datetime(2026, 12, 27, tzinfo=timezone.utc), folder=folder, **more).files()


def test_the_heat_map_shows_approved_groups_only(made):
    _store, folder, build = made
    assert "techniques.html" not in build()
    (folder / "my_site.yaml").write_text("pages: {watch: 2026-12-27}", "utf-8")
    pages = build()
    page, data = pages["techniques.html"], pages["data/techniques.csv"]
    assert 'data-t="T1566.001"' in page and "T1485" not in page + data and "Sandworm" not in page + data
    proof = json.loads(re.search(r'id="evidence">(.*?)</script>', page, re.S)[1])
    assert proof["groups"] == ["UAC-0050"] and proof["rows"] == [[0, "T1566.001", "2026-05-01", "https://x.example/1", "A <report>", "</script><b>"]]      # and it can't break out of the page
    assert 'data-t="T1566.001"' in pages["start.html"] and pages["start.html"].count('id="heat"') == 1


def test_the_limits_are_said_where_the_list_is(made):
    _store, _folder, build = made
    pages = build(preview=True)
    for name in ("start.html", "groups.html", "campaigns.html", "techniques.html"):
        assert "відоме відоме" in pages[name] and "не вичерпний" in pages[name] and "моделювання загроз" in pages[name], name
    assert "Невідоме відоме" in pages["groups.html"] and "known knowns" in pages["en/start.html"]


def test_reports_stand_under_their_requirement(made):
    store, _folder, build = made
    store.put("brief/20261224T120000Z.en.md", b"# Weekly brief, a to b\n")
    store.put("brief/20261224T120000Z.uk.md", b"# Weekly brief, a to b\n")
    store.put("brief/links.csv", b"brief,requirement,published,source,title,url,sectors\n2026-12-24,GIR-3,2026-12-23,x,Far away,https://x.example/far,\n2026-12-24,GIR-2,2026-12-23,x,Zimbra flaw,https://x.example/flaw,\n")
    last = build(preview=True)["start.html"].split('id="s4"')[1]
    order = [last.index(x) for x in ("GIR-1:", "GIR-2:", "x.example/flaw", "GIR-3:", "x.example/far")]
    assert order == sorted(order) and 'data-use="mail"' in last
