import csv
import io
import json
from datetime import datetime, timedelta

import httpx
import pytest

from cti import brief, team, landscape, parse, pipeline, topics
from cti.fetch import make_client
from cti.store import LocalStore
from test_run import NOW, SOURCES, Web, day, feed
from test_topics import BODY

CERT = {"id": "cert_ua", "kind": "rss", "section": "alerts", "article": "team", "hosts": ["cert.gov.ua"],
        "url": "https://cert.gov.ua/api/articles/rss", "grade": "A", "max_quiet": 90}
TEXT = """<p>UAC-0888 (субкластер UAC-0002, також відомий як Sandworm) атакує органи влади.</p>
<p>Лист від імені міністерства містив посилання на архів. Стілер BLUEFROG викрадає паролі з браузерів і створює заплановане завдання.</p>
<p>Рекомендуємо обмежити запуск mshta.exe та використання USB.</p><p><img src="data:image/png;base64,{}"></p>
<p>Індикатори кіберзагроз</p><pre>1a2b3c a.exe (REDTOAD)
powershell.exe -w 1
report.pdf.exe</pre>"""


@pytest.fixture
def web():
    return Web()


@pytest.fixture
def store(tmp_path):
    return LocalStore(tmp_path)


@pytest.fixture
def land():
    return landscape.Landscape(topics.Rules(topics.parse_misp(BODY), *topics.load_rules()))


@pytest.fixture(scope="module")
def techniques():
    return team.Techniques()


# ---------- which reports are about an attack on Ukraine ----------

@pytest.mark.parametrize("title, text, expected", [
    ("Gamaredon targets Ukrainian ministries", "The PteroPaste malware", ["Gamaredon Group"]),
    ("Sandworm deploys new wiper against Ukrainian energy firms", "", ["Sandworm"]),
    ("Turla", "The espionage group compromised machines in Ukraine.", ["Turla"]),
    ("InvisiMole is back", "Ukrainian ministries were hit in May.", ["InvisiMole"]),
    ("Атаки Sandworm проти енергетики України", "", ["Sandworm"]),
    # Ukraine is in the story, but not as the victim
    ("Ukrainian police arrest FIN7 members", "The group attacked 28 companies.", None),
    ("APT28 targets countries that support Ukraine", "", None),
    ("APT28 hits Poland after the invasion of Ukraine", "", None),
    ("Ukrainian national charged over APT28 attacks", "", None),
    ("Pro-Ukrainian hacktivists attack a Russian airline", "", None),
    ("Kimsuky phishing in South Korea", "", None),
    # groups that attack others
    ("Cyber Partisans attack a railway near Ukraine", "", None),
    ("A threat report on nothing in particular that targeted Ukraine", "", None)])
def test_who_attacks_ukraine(land, title, text, expected):
    seen = land.read(title, text, False)
    assert (seen and seen[0]) == expected


def test_a_passing_mention_does_not_count(land):
    assert land.read("Sandworm in Poland", "Filler sentence. " * 150 + "It also attacked Ukraine once.", False) is None


def test_tools(land):
    text = 'Loads BLUEFROG and the REDTOAD.V2 backdoor, then DarkCrystal RAT (DCRAT) over HTTPS with POWERSHELL. A "FAKENAME.exe" file. C:\\TEMP\\PATHNAME'
    assert land.tools_in("", text, True) == ["BLUEFROG", "DCRat", "REDTOAD.V2"]
    assert land.tools_in("Report", "The AcmeStealer malware spread. " + "x " * 60 + "SHOUTING here", False) == ["AcmeStealer"]


def test_a_group_nobody_judged_is_reported(land):
    rows = [{"id": "1", "date": "2026-12-01", "source": "x", "url": "https://x.test/1", "title": "", "groups": ["UAC-0999"], "tools": ["ONE"], "run": "2"},
            {"id": "2", "date": "2026-12-02", "source": "x", "url": "https://x.test/2", "title": "", "groups": ["UAC-0999"], "tools": ["ONE", "TWO"], "run": "3"}]
    first, second = land.news(rows, "1")
    assert first["new"] and not first["judged"] and first["tools"] == ["ONE"] and not second["new"] and second["tools"] == ["TWO"]
    assert land.news(rows, "2") == [second] and land.news(rows, "3") == []


def test_the_shipped_list(land, store):
    rows = land.rows(store)
    page, table = land.page(rows, NOW, brief.escape), land.table(rows, NOW)
    groups = {g["group"]: g for g in table}
    assert {"APT28", "Sandworm", "Gamaredon Group", "UAC-0050", "UAC-0244"} <= set(groups) and "UAC-0010" not in groups and "UAC-0247" not in groups
    assert groups["UAC-0050"]["most_active"] and groups["UAC-0050"]["aim"] == "mass" and groups["APT28"]["aim"] == "targeted" and groups["Sandworm"]["aim"] == "both"
    assert "HELLTAG" in page.split("Not attributed")[1]
    for g in table:         # everything is judged except what the sources don't say
        assert g["aim"] != "unclear", g["group"]
    assert groups["UAC-0150"]["probably"] and "**UAC-0150**, probably" in page and not groups["UAC-0050"]["probably"]


def test_every_group_says_how_it_gets_in_and_whom_it_goes_after(land, store):
    uk = landscape.language.load("uk")
    for g in land.table(land.rows(store), NOW):
        assert g["path"] and len(g["path"]) <= 140 and uk(g["path"]) != g["path"], g["group"]
        assert ("any" in g["hits"]) == (g["aim"] in ("mass", "both")), g["group"]       # "attacks anyone" and "goes after everyone" must agree
    assert all(uk(name) != name for name in land.sectors.values())


def test_a_bank_sees_what_can_hit_a_bank(land, store):
    said = {"UAC-0050", "UAC-0006"}
    rows = [{**r, "victims": {"finance": "They attacked banks"}} if set(r["groups"]) <= said and r["groups"] else r for r in land.rows(store)]
    table = land.table(rows, NOW)
    shown, hidden = ([g["group"] for g in part] for part in land.for_sector(table, "finance"))
    assert {"UAC-0050", "UAC-0277"} <= set(shown) and {"Turla", "UAC-0200"} <= set(hidden) and len(shown) + len(hidden) == len(table)
    assert max(shown.index(n) for n in ("UAC-0050", "UAC-0006")) < shown.index("UAC-0277")        # those that name banks come first


def test_active_this_week_and_new(land, store):
    now = datetime(2026, 12, 27, tzinfo=NOW.tzinfo)
    entry = lambda i, day, tools, **more: {"id": i, "date": day, "source": "x", "url": f"https://x.test/{i}", "title": "", "groups": ["UAC-0999"], "tools": tools, "run": "1", **more}
    one = lambda rows: next(g for g in land.table(rows, now) if g["group"] == "UAC-0999")
    first = one([entry("1", "2026-12-26", ["AAA"])])
    assert first["week"] and not first["new_ttp"]                                                # nothing to compare with yet
    assert one([entry("1", "2026-01-01", ["AAA"]), entry("2", "2026-12-26", ["AAA"])])["new_ttp"] is False
    fresh = one([entry("1", "2026-01-01", ["AAA"]), entry("2", "2026-12-26", ["AAA", "BBB"])])
    assert fresh["new_ttp"] and fresh["fresh"][0]["what"] == "New tools: BBB"
    old = one([entry("1", "2026-01-01", ["AAA"]), entry("2", "2026-12-26", ["BBB"], until="2026-06-30")])
    assert not old["week"] and not old["new_ttp"] and old["last"] == "2026-12-26"                # a fresh report about old attacks
    assert {g["group"] for g in land.table(land.rows(store), now) if g["week"]} == {"Azalea campaign", "GitPower campaign"}


def test_the_compact_list(land, store):
    rows, now = land.rows(store), datetime(2026, 12, 27, tzinfo=NOW.tzinfo)
    text = land.compact(rows, now)
    data = json.loads(text)
    assert len(text.encode()) < 60_000 and len(data["groups"]) == len(land.table(rows, now)) and data["sectors"]["finance"] == ["Banks and finance", "Банки й фінанси"]
    assert json.loads(land.compact(rows, now, True))["groups"] == []          # nobody has approved anything yet


def test_threats_not_seen_here_yet(land, store):
    rows = land.rows(store)
    assert {e["name"] for e in land.not_here_yet(rows)} == {"Warlock", "MSP360", "Storm-3068"} and "Not reported in Ukraine yet" in land.page(rows, NOW, brief.escape)
    here = {"id": "9", "date": "2026-12-20", "source": "x", "url": "https://x.test/9", "title": "", "groups": ["UAC-0999"], "tools": ["warlock"], "run": "1"}
    assert "Warlock" not in {e["name"] for e in land.not_here_yet([*rows, here])}


def test_only_approved_groups_are_released(land, store):
    rows = land.rows(store)
    assert len(land.sheet(rows, NOW, True).splitlines()) == 1        # nobody has approved anything yet
    land.judged["apt28"] = {**land.judged["apt28"], "reviewed": "2026-12-26"}
    assert [r.split(",")[0] for r in land.sheet(rows, NOW, True).splitlines()[1:]] == ["APT28"]


def test_your_file_wins(tmp_path):
    (tmp_path / "landscape.yaml").write_text("groups: [{name: A1, aim: mass, goal: money}]\nhide: [B1]")
    (tmp_path / "my_landscape.yaml").write_text("groups: [{name: A1, aim: targeted}]\nhide: [C1]")
    _, groups, _, hide, *_ = landscape.load_config(tmp_path)
    assert groups["a1"]["aim"] == "targeted" and groups["a1"]["goal"] == "money" and hide == {"b1", "c1"}
    for bad in ("groups: [{name: A1, aim: often}]", "elsewhere: [{name: X}]", "groups: [{name: A1, hits: [nobody]}]", "group: []", "reports: [{date: 2026-01-01}]", "- x", "{"):
        (tmp_path / "my_landscape.yaml").write_text(bad)
        with pytest.raises(SystemExit):
            landscape.load_config(tmp_path)


def test_old_and_damaged_landscape_files(store):
    row = {"id": "1", "date": "2020-01-01", "source": "x", "url": "u", "title": "", "groups": [], "tools": [], "run": ""}
    landscape.add(store, [row, {**row, "id": "2", "date": "2026-12-01"}])
    assert landscape.drop_old(store, NOW, "forever") == 0 and landscape.drop_old(store, NOW, 1100) == 1
    store.put(landscape.KEY, b"{broken")
    assert landscape.saved(store) == [] and store.get(landscape.KEY + ".broken") == b"{broken"


# ---------- techniques ----------

@pytest.mark.parametrize("text, expected", [
    ("Лист містив посилання на архів.", {"T1566.002"}), ("Електронний лист із вкладенням у вигляді архіву.", {"T1566.001"}),
    ("Запуск через msiexec.exe з MSI-файлу.", {"T1218.007"}), ("Дані передаються до Telegram.", {"T1567"}),
    ("Застосовано експлойт CVE-2026-21509.", {"T1203"}), ("Дані стираються вайпером через групові політики.", {"T1485", "T1484.001"}),
    ("Рекомендуємо вимкнути макроси та PowerShell.", set()), ("Доцільно обмежити запуск mshta.exe.", set()),
    ("Нотаріуси мають доступ до державних реєстрів.", set()), ("CERT-UA створено кластер UAC-0277.", set()),
    ("Зведена статистика за півріччя.", set())])
def test_mapping(techniques, text, expected):
    assert set(techniques.mapped(text)) == expected


def test_retired_numbers_are_replaced(techniques):
    assert techniques.stated("T1562.001, T1656 and T1059.001 but not T9999") == ["T1059.001", "T1684.001", "T1685"]
    assert not set(techniques.names) & set(techniques.retired)


# ---------- the CERT-UA table ----------

def xml_list(items, total):
    body = "".join(f"<items><id>{n}</id><title>{t}</title><description>x</description><date>{d}</date><tags><tags><id>30</id><name>x</name></tags></tags></items>" for n, t, d in items)
    return f"<ResponseArticleRecommendationDTO><items>{body}</items><count>{total}</count><tags><tags><id>1</id></tags></tags></ResponseArticleRecommendationDTO>"


def test_both_formats_of_the_list():
    items = [("7", "A", "15.04.2026"), ("6", "B", "01.02.2026")]
    as_json = json.dumps({"items": [{"id": int(n), "title": t, "date": d} for n, t, d in items], "count": 9}).encode()
    assert team._listed(xml_list(items, 9).encode()) == team._listed(as_json) == ([("7", "A", datetime(2026, 4, 15)), ("6", "B", datetime(2026, 2, 1))], 9)
    assert team._listed(xml_list([], 9).encode()) == ([], 9)


class Archive(Web):
    """23 old reports, 5 to a page, newest first."""

    def __init__(self):
        super().__init__()
        self.reports = [(100 + n, f"UAC-0888: атака {n} (CERT-UA#{n})", f"{1 + n:02}.11.2026") for n in range(23)][::-1]
        self.down = set()

    def __call__(self, request):
        url = request.url
        if url.host != "cert.gov.ua":
            return super().__call__(request)
        self.asked.append(str(url))
        if url.path in self.down:
            return httpx.Response(404)
        if url.path.endswith("/all"):
            at = int(url.params["page"]) * 5
            return httpx.Response(200, text=xml_list(self.reports[at:at + 5], len(self.reports)))
        if url.path.endswith("/byId"):
            return httpx.Response(200, json={"description": "", "text": TEXT.replace("{}", "QUJD" * 5000)})
        return httpx.Response(200, text=feed())


def run(store, web, now=NOW):
    with make_client(httpx.MockTransport(web)) as client:
        return pipeline.run(store, client, SOURCES + [CERT], frozenset(), now=now, sleep=lambda s: None)[0]


def test_the_archive_is_read_bit_by_bit(store):
    web = Archive()
    counts = []
    for n in range(4):
        run(store, web, NOW + timedelta(hours=12 * n))
        counts.append(len(team.saved(store)))
    assert counts == [15, 23, 23, 23] and pipeline.load_state(store)["cert_ua"]["done"]
    web.asked.clear()
    web.reports.insert(0, (200, "UAC-0888: BLUEFROG", "26.12.2026"))
    run_id = run(store, web, NOW + timedelta(hours=48))
    assert sum("/byId" in u for u in web.asked) == 1 and sum("/all" in u for u in web.asked) == 1       # only the new one
    rows = team.saved(store)
    assert rows[-1]["run"] == run_id and not rows[0]["run"] and "base64" not in rows[0]["text"]


def test_a_broken_archive_waits_for_the_next_run(store):
    web = Archive()
    web.down = {"/api/articles/all"}
    run(store, web)
    state = pipeline.load_state(store)
    assert any("CERT-UA table: HTTP 404" in t for t in brief.feed_trouble(state, SOURCES, NOW))
    web.down = set()
    run(store, web, NOW + timedelta(hours=12))
    state = pipeline.load_state(store)
    assert len(team.saved(store)) == 15 and not any("CERT-UA" in t for t in brief.feed_trouble(state, SOURCES, NOW))


def test_the_table(store, land, techniques):
    text = parse.team_text(json.dumps({"text": TEXT.replace("{}", "QUJD")}).encode())
    team.add(store, [team.row(5, "Атака UAC-0888 (CERT-UA#12345)", text, NOW, "r1")])
    team.add(store, [team.row(5, "Атака UAC-0888 (CERT-UA#12345)", text, NOW, "r2")])
    assert [r["run"] for r in team.saved(store)] == ["r1"]
    [line] = csv.DictReader(io.StringIO(team.sheet(team.saved(store), land, techniques).lstrip("\ufeff")))
    assert tuple(line) == team.COLUMNS and line["report_id"] == "CERT-UA#12345" and line["clusters"] == "UAC-0888" and line["tools"] == "BLUEFROG; REDTOAD"
    assert "субкластер UAC-0002" in line["attribution_text"] and "Індикатори" not in line["report_text"]
    assert {t.split()[0] for t in line["ttps_mapped"].split("; ")} == {"T1566.002", "T1684.001", "T1555.003", "T1053.005", "T1059.001", "T1036.007"}


def test_text_cannot_run_as_a_formula(land, techniques):
    sheet = team.sheet([team.row(5, "=HYPERLINK(1)", "@SUM(1)", NOW)], land, techniques)
    [line] = csv.DictReader(io.StringIO(sheet.lstrip("\ufeff")))
    assert line["title"] == "'=HYPERLINK(1)" and line["report_text"] == "'@SUM(1)"


def test_new_attacks_reach_the_brief(store, monkeypatch):
    from cti import __main__ as cli
    web = Archive()
    for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "GITHUB_ACTIONS", "GITHUB_STEP_SUMMARY"):
        monkeypatch.delenv(name, raising=False)

    def publish(now):
        run_id = run(store, web, now)
        with make_client(httpx.MockTransport(web)) as client:
            cli.publish_brief(store, client, SOURCES + [CERT], run_id)
        return run_id, store.get(f"brief/{run_id}.en.md").decode()

    assert "new tools" not in publish(NOW)[1]          # nothing to compare the first list with
    web.reports.insert(0, (200, "UAC-0888: GREENFISH", "25.12.2026"))
    web.pages["https://blog.test/feed"] = feed(("Gamaredon targets Ukrainian ministries", "https://blog.test/gama", day(0), "x"))
    web.pages["https://blog.test/gama"] = "<article><p>It used the NEWTOAD backdoor.</p></article>"
    run_id, text = publish(NOW + timedelta(days=1))
    news = text.split("EEI-1.3")[1].split("EEI-1.4")[0]
    assert "GREENFISH" in news and "Gamaredon Group: new tools NEWTOAD" in news
    assert store.get(landscape.PAGE) and store.get(landscape.TABLE) and store.get(team.TABLE)
    before = landscape.saved(store)
    pipeline.replay(store, SOURCES + [CERT], frozenset(), run_id)
    assert landscape.saved(store) == before
