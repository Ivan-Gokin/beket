import json
from datetime import timedelta
from pathlib import Path

import pytest

from cti import brief, cleanup, pipeline, topics
from test_run import NOW, SOURCES, Web, day, feed, go, items, listing, store, web  # noqa: F401
from cti.fetch import make_client
import httpx

LIST = json.loads((Path(__file__).parent / "data/groups.json").read_text("utf-8"))
FILLER = [{"value": f"Filler{n} Group{n}", "meta": {}} for n in range(topics.MIN_GROUPS)]
BODY = json.dumps({"values": LIST["values"] + FILLER})
MISP = {"id": "groups", "kind": "groups", "url": "https://misp.test/g.json", "grade": "C"}


@pytest.fixture
def rules():
    return topics.Rules(topics.parse_misp(BODY), *topics.load_rules())


@pytest.mark.parametrize("text, groups", [
    ("Fancy Bear phishes again", ["APT28"]), ("APT 28 and APT-28", ["APT28"]), ("Sandworm-linked wiper", ["Sandworm"]),
    ("UAC-0010 returns", ["Gamaredon Group"]), ("Midnight Blizzard", ["APT29"]), ("NoName057(16) DDoS", ["NoName057(16)"]),
    ("Cadet Blizzard", ["Cadet Blizzard"]),                 # listed under two groups, so it stands for itself
    ("Grizzly Steppe", ["Grizzly Steppe"]),
    ("A snake at the summit, in a castle of Calcium. Snake, SUMMIT, Group 100", []),       # ordinary words
    ("fancy bear costume, a sandworm in Dune", []), ("https://x.test/apt28x and turla.example.com", [])])
def test_group_names(rules, text, groups):
    assert sorted(rules.groups_in(text)) == groups


@pytest.mark.parametrize("title, expected", [
    ("New wiper hits Ukrainian grid", ["Ukraine"]), ("Нова атака на органи влади України", ["Ukraine"]), ("UAC-0777 phishing", ["Ukraine"]),
    ("Turla backdoor in Europe", ["Russian groups"]), ("Cadet Blizzard returns", ["Russian groups"]), ("InvisiMole is back", ["Ukraine"]),
    ("Kimsuky in South Korea", []), ("Cyber Partisans claim a breach", []), ("Angry Likho phishing", []), ("UAC-bypass on Windows", [])])
def test_topics(rules, title, expected):
    assert rules.about(title, "")[1] == expected


def test_a_passing_mention_is_not_the_topic(rules):
    long = "Ransomware in retail. " * 100
    assert rules.about("Ransomware", long + "Like APT28 and Ukraine.") == ([], [])
    assert rules.about("Ransomware", long + "APT28. " * 3) == (["APT28"], ["Russian groups"])


def test_an_unlisted_uac_number_is_suggested_not_applied(rules):
    text = "Кластер UAC-0888 (Sandworm) атакував. UAC-0010 (Armageddon, Gamaredon). UAC-0889 (GAMYBEAR)"
    assert rules.aliases_to_check(text) == [("UAC-0888", "Sandworm")]
    assert list(rules.groups_in("UAC-0888")) == ["UAC-0888"]       # stands for itself


@pytest.mark.parametrize("body", ["{}", "[]", "<html>", '{"values": []}', '{"values": [1]}', json.dumps({"values": [{"value": 5}] * 400})])
def test_a_broken_list_is_refused(body):
    with pytest.raises(ValueError):
        topics.parse_misp(body)


def test_mistakes_in_your_files_are_explained(tmp_path):
    for name, text in (("my_groups.yaml", "- {also: [x]}"), ("my_groups.yaml", "- {name: A, also: B}"), ("my_groups.yaml", "- {"),
                       ("my_topics.yaml", "- {topic: X}"), ("my_topics.yaml", "- {topic: X, words: energy}")):
        (tmp_path / name).write_text(text)
        with pytest.raises(SystemExit):
            topics.load_rules(tmp_path)
        (tmp_path / name).unlink()


def test_the_files_can_be_missing_or_empty(tmp_path):
    assert topics.load_rules(tmp_path) == ([], [])


def run(store, web, now=NOW):  # noqa: F811
    with make_client(httpx.MockTransport(web)) as client:
        return pipeline.run(store, client, SOURCES + [MISP], frozenset(), now=now, sleep=lambda s: None)


def test_your_topics_come_first(store, web):  # noqa: F811
    web.pages[MISP["url"]] = (BODY, "v1")
    web.pages["https://blog.test/feed"] = feed(("Fancy Bear in Poland", "https://blog.test/new", day(1), "x"), ("Shop breach", "https://blog.test/2", day(1), "x"))
    web.pages["https://blog.test/new"] = "<article><p>UAC-0888 (Sandworm) helped.</p></article>"
    run_id, _ = run(store, web)
    text = listing(store, run_id)
    assert "Fancy Bear in Poland (blog) · APT28" in text and "Shop breach" not in text and "served no requirement: 2" in text
    assert "also: [UAC-0888]" in text and items(store)["Fancy Bear in Poland"]["topics"] == ["Ukraine", "Russian groups"]
    before = items(store)
    pipeline.replay(store, SOURCES + [MISP], frozenset(), run_id)
    assert items(store) == before


def test_the_last_good_list_stays_in_use(store, web):  # noqa: F811
    web.pages[MISP["url"]] = (BODY, "v1")
    run(store, web)
    good = store.get(topics.KEY)
    for n, answer in enumerate((500, 404, "<html>moved</html>", '{"values": []}'), 1):
        web.pages[MISP["url"]] = answer
        run_id, failures = run(store, web, NOW + timedelta(hours=12 * n))
        assert "groups" in failures and store.get(topics.KEY) == good
    assert "groups: failed 4 runs" in "".join(brief.feed_trouble(pipeline.load_state(store), SOURCES + [MISP], NOW))


def test_a_lost_or_damaged_copy_is_downloaded_again(store, web):  # noqa: F811
    web.pages[MISP["url"]] = (BODY, "v1")
    run(store, web)
    good = store.get(topics.KEY)
    for n, damage in enumerate((lambda: store.delete(topics.KEY), lambda: store.put(topics.KEY, b"{broken")), 1):
        damage()
        run(store, web, NOW + timedelta(hours=n))
        assert store.get(topics.KEY) == good


# ---------- cleanup ----------

def old(days, name="blog.feed.jsonl"):
    at = NOW - timedelta(days=days)
    run_id = f"{at:%Y%m%dT%H%M%SZ}"
    return f"raw/{at:%Y/%m/%d}/{run_id}/{name}", f"items/year={at:%Y}/month={at:%m}/{run_id}.parquet", f"brief/{run_id}.uk.md"


KEEP_ALWAYS = ["state/state.json", topics.KEY, "inbox/abc.json", "raw/2020/01/01/20200101T000000Z/notes.txt", "raw/readme.txt",
               "items/mine.parquet", "brief/my notes.md", "brief/links.csv", "other/20200101T000000Z.md", "brief/20200101T000000Z.md", "digest/20200101T000000Z.md"]


def test_only_old_data_goes(store):  # noqa: F811
    for key in KEEP_ALWAYS:
        store.put(key, b"x")
    for days in (1, 29, 31, 366, 399, 401):
        for key in (*old(days), old(days, "manual.reports.jsonl")[0]):
            store.put(key, b"x")
    state = {"last_brief": f"{NOW:%Y%m%dT%H%M%SZ}"}
    gone = set(cleanup.clean(store, state, NOW, cleanup.KEEP))
    assert gone == {old(d)[0] for d in (31, 366, 399, 401)} | {old(d, "manual.reports.jsonl")[0] for d in (366, 399, 401)} | set(old(401)[1:])
    assert not [k for k in KEEP_ALWAYS if store.get(k) is None]
    assert cleanup.clean(store, state, NOW, cleanup.KEEP) == []


def test_tables_you_have_not_seen_are_kept(store):  # noqa: F811
    store.put(old(500)[1], b"x")
    assert cleanup.old_files(store, {}, NOW, cleanup.KEEP) == []


def test_forever_and_the_minimum(store, tmp_path):  # noqa: F811
    store.put(old(500)[0], b"x")
    assert cleanup.old_files(store, {}, NOW, {**cleanup.KEEP, "raw": "forever"}) == []
    path = tmp_path / "my_settings.yaml"
    path.write_text("keep_days: {raw: 45, briefs: forever}")
    assert cleanup.load_keep(tmp_path) == {"raw": 45, "added": 365, "tables": 400, "briefs": "forever", "landscape": "forever"}
    for bad in ("keep_days: {raw: 0}", "keep_days: {raw: 7}", "keep_days: {raw: true}", "keep_days: {state: 90}", "keep: {raw: 90}", "keep_days: 5", "- a", "{"):
        path.write_text(bad)
        with pytest.raises(SystemExit):
            cleanup.load_keep(tmp_path)


def publish(store, web, run_id, monkeypatch):  # noqa: F811
    from cti import __main__ as cli
    for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "GITHUB_ACTIONS", "GITHUB_STEP_SUMMARY"):
        monkeypatch.delenv(name, raising=False)
    with make_client(httpx.MockTransport(web)) as client:
        cli.publish_brief(store, client, SOURCES, run_id)


def test_cleanup_follows_the_list_and_cannot_break_it(store, web, monkeypatch, capsys):  # noqa: F811
    store.put(old(200)[0], b"x")
    run_id, _ = go(store, web)
    publish(store, web, run_id, monkeypatch)
    assert "Deleted 1 old files" in capsys.readouterr().out and store.get(old(200)[0]) is None

    def refuse(key):
        raise PermissionError
    store.put(old(200)[0], b"x")
    later = NOW + timedelta(days=9)
    run_id, _ = go(store, web, later)
    monkeypatch.setattr(cleanup, "clean", lambda *a: refuse("x"))
    publish(store, web, run_id, monkeypatch)
    state = pipeline.load_state(store)
    assert state["last_brief"] == run_id and "not deleted" in capsys.readouterr().out
    assert any("has not been deleted since 2026-12-24" in t for t in brief.feed_trouble(state, SOURCES, later))
