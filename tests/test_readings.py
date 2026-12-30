"""What somebody read in a report beats what the word rules found in it."""
import pytest

from cti import landscape, readings, ttps

SECTORS = landscape.load_config()[6]
URL = "https://x.example/1"


def row(**more):
    return {"id": "1", "date": "2026-05-01", "groups": ["A"], "source": "S", "title": "T", "url": URL, "ttps": {"T1059.001": "PowerShell"}, "victims": {"state": "found by a rule", "health": ""}, **more}


def test_a_reading_replaces_the_word_rules():
    r = readings.apply(row(), {URL: {"": {"victims": {"any": "mass mailing", "defence": "soldiers"}, "did": {"T1105": "downloads"}, "can": {"T1113": "screenshots"}, "extract": False}}})
    assert r["victims"] == {"health": "", "defence": "soldiers"}         # what a person wrote stays, and "any" is only a note
    assert [(x["technique"], x["how"], x["words"]) for x in ttps.evidence([r], ttps.Attack())] == [("T1105", readings.READ, "downloads"), ("T1113", readings.ABLE, "screenshots")]
    assert readings.apply(row(), {}) == row()


def test_a_report_about_two_groups_keeps_them_apart(tmp_path):
    (tmp_path / "readings.yaml").write_text(f'reports:\n  "{URL}": {{extract: true, groups: {{A: {{did: {{T1105: a}}}}, B: {{did: {{T1485: b}}, can: {{T1113: c}}}}}}}}\n')
    known = readings.load(SECTORS, tmp_path)
    assert readings.apply(row(), known)["how"] == {"T1105": readings.EXTRACT}
    assert readings.apply(row(groups=["B"]), known)["how"] == {"T1485": readings.EXTRACT, "T1113": readings.EXTRACT_ABLE}
    assert readings.apply(row(groups=["C"]), known) == row(groups=["C"])          # the report doesn't say it about C


def test_the_shared_file_is_sound():
    found, known = readings.load(SECTORS), ttps.Attack().techniques
    assert len(found) > 140 and {t for g in found.values() for r in g.values() for t in (*r["did"], *r["can"])} <= set(known)
    assert max(len(w) for g in found.values() for r in g.values() for k in ("victims", "did", "can") for w in r[k].values()) < 120            # a retelling, never the report's text


def test_your_own_reading_comes_first(tmp_path):
    (tmp_path / "readings.yaml").write_text(f'reports:\n  "{URL}": {{did: {{T1105: a}}, can: {{T1113: b}}}}\n')
    (tmp_path / "my_readings.yaml").write_text("# empty\n")
    assert readings.load(SECTORS, tmp_path)[URL][""]["can"] == {"T1113": "b"}
    (tmp_path / "my_readings.yaml").write_text(f'reports:\n  "{URL}": {{did: {{T1566.001: c}}}}\n')
    assert readings.load(SECTORS, tmp_path)[URL] == {"": {"victims": {}, "did": {"T1566.001": "c"}, "can": {}, "extract": False}}


@pytest.mark.parametrize("bad", ['"http://x.example/1": {did: {T1105: a}}', f'"{URL}": {{done: {{T1105: a}}}}', f'"{URL}": {{victims: {{space: a}}}}', f'"{URL}": {{did: {{T1105: a}}, can: {{T1105: a}}}}', f'"{URL}": {{did: {{T1105: }}}}', f'"{URL}": {{groups: {{A: {{did: {{T1105: a}}}}}}, did: {{T1105: a}}}}', f'"{URL}": {{extract: maybe, did: {{T1105: a}}}}'])
def test_a_mistake_is_named(tmp_path, bad):
    (tmp_path / "readings.yaml").write_text(f"reports:\n  {bad}\n")
    with pytest.raises(SystemExit, match="readings.yaml"):
        readings.load(SECTORS, tmp_path)


def test_the_latest_month_counts(tmp_path):
    entry = "  - {{period: p, source: S, url: 'https://x.example/{0}', last: {{UAC-0001: '{1}'}}}}\n"
    (tmp_path / "activity.yaml").write_text("reports:\n" + entry.format(1, "2025-03") + entry.format(2, "2026-02") + entry.format(3, "2025-12"))
    assert readings.activity(tmp_path) == {"UAC-0001": {"month": "2026-02", "by": "S", "url": "https://x.example/2"}}
    (tmp_path / "activity.yaml").write_text("reports:\n" + entry.format(1, "2025-13"))
    with pytest.raises(SystemExit, match="activity.yaml"):
        readings.activity(tmp_path)
