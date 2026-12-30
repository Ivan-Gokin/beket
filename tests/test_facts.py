"""facts.json is read by other projects, so its shape is a promise."""
import json
from datetime import datetime, timezone

from cti import __main__ as cli, content, facts, team, topics
from cti.store import LocalStore

NOW = datetime(2026, 12, 27, tzinfo=timezone.utc)


def build(tmp_path, public=True):
    from cti import landscape, relations
    store = LocalStore(tmp_path, public)
    rules = topics.load(store)
    land, links, rows = landscape.Landscape(rules), relations.Links(rules), [team.row(7, "UAC-0050: розсилка (CERT-UA#12345)", "Private words. UAC-0050 надсилає вкладення банкам. CVE-2026-11111. Remcos", NOW)]
    team.add(store, rows, lambda r: team.digest(r, land, team.Techniques(), links))
    cli.write_landscape(store, NOW)
    return json.loads(store.get(facts.KEY)), store


def test_the_shape_that_others_rely_on(tmp_path):
    out, store = build(tmp_path)
    assert out["schema"] == 1 and set(out) == {"schema", "made", "country", "sectors", "activity", "groups", "reports"}
    assert set(out["groups"][0]) == {"name", "clusters", "also", "attribution", "aim", "sectors", "victims", "ways", "first", "seen", "reviewed"}
    assert set(out["reports"][0]) == {"url", "date", "seen", "title", "source", "official", "numbers", "groups", "sectors", "tools", "techniques", "cves"}
    assert len({r["url"] for r in out["reports"]}) == len(out["reports"]) and all(r["url"].startswith("https://") for r in out["reports"])
    assert {g for r in out["reports"] for g in r["groups"]} == {g["name"] for g in out["groups"]}          # every reference resolves
    assert {s for x in (*out["groups"], *out["reports"]) for s in x["sectors"]} <= set(out["sectors"])


def test_a_report_of_the_national_team(tmp_path):
    out, store = build(tmp_path)
    mine = next(r for r in out["reports"] if r["url"] == content.PLACE.page.format(7))
    assert mine["official"] and mine["numbers"] == ["CERT-UA#12345"] and mine["groups"] == ["UAC-0050"] and mine["cves"] == ["CVE-2026-11111"] and mine["sectors"] == ["finance"] and mine["techniques"] == {"T1566.001": "found by words"}
    assert "Private words" not in store.get(facts.KEY).decode()


def test_when_a_group_was_last_active(tmp_path):
    """Also for groups that no report in the list covers: a group can stay active long after anyone wrote about it."""
    out, _store = build(tmp_path)
    assert out["activity"]["UAC-0020"]["month"] == "2026-08" and not [g for g in out["groups"] if "UAC-0020" in g["clusters"]]
    assert all(set(a) == {"month", "by", "url"} for a in out["activity"].values())


def test_a_number_finds_its_group(tmp_path):
    """The key between projects: each cluster number belongs to one group."""
    groups = build(tmp_path)[0]["groups"]
    owner = {}
    for g in groups:
        for n in g["clusters"]:
            assert owner.setdefault(n, g["name"]) == g["name"]
    assert owner["UAC-0001"] == "APT28" and owner["UAC-0002"] == "Sandworm" == owner["UAC-0133"] and owner["UAC-0247"] == "UAC-0244" and owner["UAC-0255"] == "Cyber Serp"
    assert not [n for g in groups for n in g["also"] if n.upper().startswith("UAC-")] and "Shuckworm" in next(g for g in groups if g["name"] == "Gamaredon Group")["also"]


def test_it_says_facts_not_conclusions(tmp_path):
    text = build(tmp_path)[1].get(facts.KEY).decode()
    assert not any(f'"{word}"' in text for word in ("risk", "likelihood", "controls", "advice", "check", "note", "goal"))
