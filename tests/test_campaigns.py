"""Campaigns are put together from reports; nobody keeps a list."""
from datetime import datetime, timezone

from cti import landscape, site, topics
from cti.store import LocalStore

LAND = landscape.Landscape(topics.Rules([], *topics.load_rules()))


def row(day, *groups, url="", tools=(), until=""):
    return {"id": f"{day}{groups}", "date": day, "until": until or day, "groups": list(groups), "tools": list(tools), "url": url or f"https://x.example/{day}", "title": "", "source": "x", "run": ""}


def spans(rows):
    return [(c["group"], c["start"], c["seen"], len(c["reports"])) for c in LAND.campaigns(rows)]


def test_close_attacks_are_one_campaign():
    assert spans([row("2026-01-01", "A"), row("2026-02-10", "A"), row("2026-06-01", "A"), row("2026-02-10", "B")]) == [("A", "2026-06-01", "2026-06-01", 1), ("B", "2026-02-10", "2026-02-10", 1), ("A", "2026-01-01", "2026-02-10", 2)]


def test_the_same_tool_holds_a_campaign_together_longer():
    assert len(spans([row("2026-01-01", "A", tools=["X"]), row("2026-05-01", "A", tools=["X", "Y"])])) == 1
    assert len(spans([row("2026-01-01", "A", tools=["X"]), row("2026-05-01", "A", tools=["Y"])])) == 2 == len(spans([row("2026-01-01", "A", tools=["X"]), row("2026-09-01", "A", tools=["X"])]))


def test_dates_are_those_of_the_attacks():
    assert spans([row("2026-10-22", "A", until="2025-09-17")]) == [("A", "2025-09-17", "2025-09-17", 1)]


def test_an_overview_starts_nothing():
    """A half-year report on ten groups is no campaign, but it can be one more source for a known one."""
    overview = [row("2026-07-01", g, url="https://x.example/half-year") for g in "ABC"]
    assert spans(overview) == [] and spans([row("2026-06-20", "A"), *overview]) == [("A", "2026-06-20", "2026-07-01", 2)]
    assert spans([row("2026-07-01", "A", "B")]) == []          # it doesn't say who did what


def test_the_page_shows_approved_groups_only(tmp_path):
    import shutil
    from cti import content
    folder, store = tmp_path / "content", LocalStore(tmp_path / "data", True)
    shutil.copytree(content.CONTENT, folder, ignore=shutil.ignore_patterns("bulletins"))
    build = lambda: site.Site(store, topics.load(store, folder), datetime(2026, 12, 27, tzinfo=timezone.utc), folder=folder).files()
    assert "campaigns.html" not in build()
    (folder / "my_landscape.yaml").write_text("groups:\n  - {name: GitPower campaign, reviewed: 2026-12-27}\n", "utf-8")
    page = build()["campaigns.html"]
    assert page.count('class="card"') == 1 and "Кампанія GitPower" in page and "Azalea" not in page and "залишили на GitHub" in page
    assert "GitPower campaign" in build()["en/campaigns.html"]
