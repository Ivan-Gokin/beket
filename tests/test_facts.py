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
    assert out["schema"] == 1 and set(out) == {"schema", "made", "country", "sectors", "families", "activity", "groups", "reports"}
    assert set(out["groups"][0]) == {"name", "clusters", "ties", "also", "family", "attribution", "aim", "sectors", "victims", "ways", "first", "seen", "reviewed"}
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


def test_how_sure_we_are_of_a_number_and_of_who_is_behind_it():
    """A number stands by a name only with a mark and a source that says so; the same goes for who is behind the group."""
    from cti import relations
    ties = {r["from"]: r for r in relations.load() if r["link"] in relations.SAME}
    assert ties["UAC-0036"]["rating"] == "A3" and ties["UAC-0190"]["rating"] == "A3" and ties["UAC-0056"]["rating"] == "A1" and ties["UAC-0026"]["rating"] == "B2"
    grades = relations.source_grades(content.CONTENT)
    assert relations.rate({"by": "Vendor nobody rated", "url": "https://vendor.test/x", "sure": ""}, grades) == "F2" and relations.rate({"by": "ESET", "url": "https://x.test", "sure": "low"}, grades) == "B4"


def test_every_number_in_the_shipped_list_has_a_source(tmp_path):
    from cti import landscape, relations
    rules = topics.load(LocalStore(tmp_path, True))
    ties = {r["from"] for r in relations.load() if r["link"] in relations.SAME}
    main = {c["numbers"][0]: next(iter(rules.groups_in(c["numbers"][0])), "") for c in landscape.clusters.load()[1]}
    everything = {n: next(iter(rules.groups_in(n)), "") for c in landscape.clusters.load()[1] for n in c["numbers"]}
    assert not [n for n, g in everything.items() if g and g != n and n not in ties], "a number that belongs to a named group needs a link with a source"
    assert main["UAC-0100"] == "UAC-0100" and main["UAC-0106"] == "XakNet"


def test_a_stored_report_follows_its_number():
    """The texts aren't kept, so when a person moves a number to another group, the stored facts have to move too."""
    from cti import landscape
    land = landscape.Landscape(topics.Rules([], [{"name": "Named"}, {"name": "UAC-0100"}, {"name": "UAC-0106", "also": ["Other"]}], []))
    stored = lambda numbers, *groups: {"id": "1", "facts": {"line": {"clusters": numbers, "group": "; ".join(groups), "country": "RU"}, "read": [list(groups), []]}}
    groups = lambda r: team.facts(r, land, None, None)["read"][0]
    assert groups(stored("UAC-0100", "Named")) == ["UAC-0100"] and team.describe(stored("UAC-0100", "Named"), land, None)["group"] == "UAC-0100"
    assert groups(stored("UAC-0100; UAC-0106", "Named")) == ["Named"] and groups(stored("UAC-0100", "Named", "Other")) == ["Named", "Other"]        # not clear which name the number gave


def test_it_says_facts_not_conclusions(tmp_path):
    text = build(tmp_path)[1].get(facts.KEY).decode()
    assert not any(f'"{word}"' in text for word in ("risk", "likelihood", "controls", "advice", "check", "note", "goal"))
