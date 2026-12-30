"""Who is behind each cluster, and tools that point from one cluster to another."""
import json
from datetime import datetime, timezone

import pytest

from cti import brief, clusters, girs, landscape, language, relations, topics
from test_landscape import land, store  # noqa: F401
from test_topics import BODY  # noqa: F401

NOW = datetime(2026, 12, 27, tzinfo=timezone.utc)


def report(groups, tools, run="", n=1):
    return {"id": str(n), "date": "2026-12-26", "source": "Vendor", "url": f"https://v.test/{n}", "title": "t", "groups": groups, "tools": tools, "run": run}


def test_the_shipped_clusters(land):  # noqa: F811
    c, uk = land.clusters, language.load("uk")
    assert len(c.all) == 68 and sum(len(x["numbers"]) for x in c.all) == 76
    assert all(uk(name) != name for name in c.families.values())
    assert c.group["UAC-0082"] == "Sandworm" and c.family["Sandworm"] == "gru" and c.family["Turla"] == "fsb"
    for x in c.all:        # nobody is named without a level of certainty
        assert bool(x["sure"]) == (x["family"] != "none"), x["numbers"]


def test_numbers_and_names_agree(land):  # noqa: F811
    """All numbers of one cluster lead to one group, and a group never has two families."""
    for x in land.clusters.all:
        assert len({next(iter(land.rules.groups_in(i))) for i in x["numbers"]}) == 1, x["numbers"]
        assert land.clusters.family[land.clusters.group[x["numbers"][0]]] == x["family"], x["numbers"]


def test_a_tool_points_to_its_only_cluster(land):  # noqa: F811
    c = land.clusters
    assert c.points_to("GIFTEDCROOK") == "UAC-0226" and c.points_to("Kazuar") == "UAC-0003" and c.points_to("PteroNew") == "UAC-0010"
    assert not any(map(c.points_to, ("Remcos", "Cobalt Strike", "CHISEL", "SPARK", "Ptero", "NEWTOOL")))        # anyone can get these, or nobody knows them


def test_hints(land):  # noqa: F811
    hints = lambda *rows, known=(): [(a, b, tools) for a, b, tools, _ in land.clusters.hints(rows, known)]
    assert hints(report(["Gorbag"], ["GIFTEDCROOK", "Remcos"])) == [("Gorbag", "UAC-0226", ["GIFTEDCROOK"])]
    assert hints(report(["Gorbag"], ["GIFTEDCROOK"]), known={("Gorbag", "UAC-0226")}) == []
    assert hints(report(["UAC-0226"], ["GIFTEDCROOK"]), report(["APT28", "UAC-0244"], ["GIFTEDCROOK"], n=2)) == []      # its own tool; a report on several groups
    assert hints(report([], ["AGINGFLY"]), report([], ["AGINGFLY"], n=2)) == [("", "UAC-0244", ["AGINGFLY"])] * 2


def test_the_list_shows_who_is_behind(land, store):  # noqa: F811
    rows = land.rows(store)
    table = {g["group"]: g["family"] for g in land.table(rows, NOW)}
    assert (table["APT28"], table["Turla"], table["Gorbag"], table["GitPower campaign"], table["UAC-0226"]) == ("gru", "fsb", "russia", "north_korea", "none")
    page = land.page(rows, NOW, brief.escape)
    behind = page.split("## By who is behind them")[1].split("\n## ")[0]
    assert "| FSB | " in behind and "**Turla**" in behind and "[UAC-0020](https://cert.gov.ua/article/37815) Vermin, 2024-08" in behind
    assert "Gorbag and UAC-0226: GIFTEDCROOK" in page
    links = relations.Links(land.rules)
    assert "Gorbag and UAC-0226" not in land.page(rows, NOW, brief.escape, links.known)       # recorded, with ESET as the source
    data = json.loads(land.compact(rows, NOW))
    assert data["families"]["fsb"] == ["FSB", "ФСБ"] and len(data["older"]) + len(table) > 60 and json.loads(land.compact(rows, NOW, True))["older"] == []


def test_a_new_hint_is_for_you_alone(land, store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(brief, "read_tables", lambda *a, **k: [])
    state = {"last_brief": "20261217T051700Z", "seen": {}, "health": {}}
    rows = [report(["Turla"], ["LAMEHUG"], "20261220T051700Z"), report(["Turla"], ["WRECKSTEEL"], "20261210T051700Z", 2)]
    check = dict(brief.to_check(store, state, [], "20261224T051700Z", girs.Requirements(), land, rows, relations.Links(land.rules)))
    assert check["Tools that point to another cluster"] == [("Turla and APT28: LAMEHUG", "https://v.test/1")]


def test_your_corrections(tmp_path):
    shared = 'families: {gru: GRU, none: Nobody}\nclusters:\n  - {numbers: [UAC-0001], name: A, family: gru, sure: high, url: "https://x.test"}\n'
    (tmp_path / "clusters.yaml").write_text(shared)
    (tmp_path / "my_clusters.yaml").write_text("clusters: [{numbers: [UAC-0001], sure: low, reviewed: 2026-12-27}]")
    (one,) = clusters.load(tmp_path)[1]
    assert (one["name"], one["sure"], one["reviewed"], one["uk"]) == ("A", "low", "2026-12-27", "A")
    for bad in ("clusters: [{numbers: UAC-0001}]", "clusters: [{numbers: [UAC-0001], family: cia}]", "clusters: [{numbers: [UAC-0001], url: 'http://x.test'}]", "clusters: [{numbers: [UAC-0001], colour: red}]",
                "clusters: [{numbers: [UAC-0002, UAC-0001], name: B, family: gru, url: 'https://x.test'}]", "tools: []", "{", "clusters: [{numbers: [UAC-0001], seen: autumn}]"):
        (tmp_path / "my_clusters.yaml").write_text(bad)
        with pytest.raises(SystemExit):
            clusters.load(tmp_path)
