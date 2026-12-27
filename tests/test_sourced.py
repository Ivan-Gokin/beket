"""Victims are what a report says, never what we think."""
import json
from datetime import datetime, timezone

import httpx
import pytest

from cti import landscape, sourced, team, topics
from cti.fetch import make_client
from cti.store import LocalStore

NOW = datetime(2026, 12, 27, tzinfo=timezone.utc)


@pytest.mark.parametrize("text, want", [
    ("The group targeted Ukrainian hospitals and local authorities in March.", {"health", "local"}),
    ("Здійснено кібератаки у відношенні державних органів та підприємств оборонно-промислового комплексу.", {"state", "arms"}),
    ("The emails impersonated a ministry and attacked nobody else.", set()),                                    # the ministry is the mask
    ("Листи нібито від міністерства надіслано бухгалтерам.", set()),                                            # unclear who is who, so nothing is claimed
    ("We recommend that hospitals protect themselves against such attacks.", set()),
    ("Hospitals are important. The malware steals files.", set()),                                              # no sentence says that they were hit
    ("Hackers used the same virus to attack hospitals in Romania.", set()), ("They attacked hospitals in Romania and Ukraine.", {"health"}),
    ("Енергетична інфраструктура вразлива до атак в умовах обстрілів.", set()),
    ("The report was prepared together with banks against fraud.", set()),
])
def test_only_a_sentence_that_names_the_target_counts(text, want):
    assert set(sourced.victims_in("", text)) == want


def test_the_words_stay_with_the_claim():
    long = "In a campaign that lasted for many months and used a great number of different servers in several countries of the region, the operators compromised two regional hospitals, one after another, and then moved on to other places nobody has listed."
    words = sourced.victims_in("", long)["health"]
    assert "hospitals" in words and len(words) <= sourced.SHOWN + 10 and words.startswith("... ")
    assert '"' not in sourced.victims_in("", 'They hit "a hospital" twice.')["health"]


def test_a_report_on_many_groups_needs_the_name(tmp_path):
    land = landscape.Landscape(topics.Rules([], *topics.load_rules()))
    land.start = [{"url": "https://x.example/half-year", "groups": [g]} for g in ("Sandworm", "UAC-0050")] + [{"url": "https://y.example/gone", "groups": ["Turla"]}, {"url": "https://cert.gov.ua/article/1", "groups": ["Turla"]}]
    page = "<html><title>Half a year</title><article>" + "<p>Sandworm attacked energy companies. UAC-0050 attacked banks. Someone attacked hospitals.</p>" + "<p>filler words here</p>" * 40 + "</article></html>"
    asked = []

    def web(request):
        asked.append(request.url.host)
        return httpx.Response(200, text=page) if request.url.host == "x.example" else httpx.Response(404)
    store = LocalStore(tmp_path)
    with make_client(httpx.MockTransport(web)) as client:
        go = lambda: sourced.read(store, client, land, team.Techniques(), ["cert.gov.ua"], lambda s: None)
        go()
        known = sourced.saved(store)["https://x.example/half-year"]
        assert {g: set(v) for g, v in known["victims"].items()} == {"Sandworm": {"critical"}, "UAC-0050": {"finance"}} and known["ttps"] == {}
        assert "filler" not in store.get(sourced.KEY).decode() and "cert.gov.ua" not in asked
        for _ in range(4):
            go()
    assert asked.count("x.example") == 1                       # read once
    assert sourced.saved(store)["https://y.example/gone"] == {"failed": sourced.TRIES}


def test_a_tick_without_a_report_is_not_shown(tmp_path):
    """landscape.yaml may hold a draft of the fields. Without a sentence in a report it stays a draft."""
    store = LocalStore(tmp_path)
    land = landscape.Landscape(topics.Rules([], *topics.load_rules()))
    group = lambda: next(g for g in land.table(land.rows(store), NOW) if g["group"] == "GitPower campaign")
    assert land.judged["gitpower campaign"]["hits"] and group()["hits"] == [] == list(group()["victims"])
    url = group()["last_url"]
    store.put(sourced.KEY, json.dumps({"version": sourced.VERSION, "reports": {url: {"groups": ["GitPower campaign"], "victims": {"GitPower campaign": {"state": "They attacked ministries"}}, "sectors": [], "ttps": {}}}}).encode())
    assert group()["hits"] == ["state"] and group()["victims"]["state"] == {"url": url, "source": group()["victims"]["state"]["source"], "date": group()["last"], "words": "They attacked ministries"}


def test_a_person_can_add_a_field_with_its_report(tmp_path):
    (tmp_path / "landscape.yaml").write_text("sectors: {any: Everyone, health: Healthcare}\ngroups: [{name: X, hits: [any]}]\nreports: [{date: 2026-12-01, source: V, url: 'https://v.example/1', groups: [X], hits: [health]}]")
    (tmp_path / "tools.yaml").write_text("kinds: {}\ntools: []")
    land = landscape.Landscape(topics.Rules([], [], []), tmp_path)
    [g] = land.table(land.rows(LocalStore(tmp_path / "d")), NOW)
    assert g["hits"] == ["any", "health"]
    (tmp_path / "my_landscape.yaml").write_text("groups: [{name: X, not_hits: [health]}]")          # the rule was wrong, says a person
    assert landscape.Landscape(topics.Rules([], [], []), tmp_path).table(land.rows(LocalStore(tmp_path / "d")), NOW)[0]["hits"] == ["any"]
    assert g["victims"]["health"]["url"] == "https://v.example/1"


def test_victims_named_in_passing():
    from cti.sourced import victims_in
    said = lambda s: set(victims_in("", s))
    assert said("Gorbag focuses on Ukrainian targets: law enforcement and justice entities.") == {"justice"}
    assert said("Листи розсилалися серед навчальних закладів та органів державної влади.") == {"education", "state"}
    assert said("Група атакує органи місцевого самоврядування та військові формування.") == {"local", "defence"}
    assert not said("Attackers sent Remote Utilities to victims in Ukraine.")
    assert not said("It targets healthcare sectors and hospitals, primarily in Europe and North America.")
    assert said("The campaign targeted Ukrainian government administration and defense organizations.") == {"state", "defence", "arms"}      # the vendor doesn't say which
    assert said("COBA targets Ukrainian defense and government organizations.") == {"state", "defence", "arms"}
    assert said("It compromised organizations in Ukraine in multiple sectors, including education, transportation, and defense.") == {"education", "industry", "defence", "arms"}
    assert not said("It copies files from the victim's removable media and mapped drives in Ukraine.")
    assert not said("They target those who provide military and/or political support to Ukraine.")
    assert not said("Attackers post on social media and use defense evasion against Ukraine.")
    assert not said("Кібератаки проводить угрупування так званих 'чорних нотаріусів'.")                 # the attackers, not the victims
    assert not said("На відміну від UAC-0002, що атакує критичну інфраструктуру, створено окремий ідентифікатор.")


def test_a_report_on_many_groups_gives_each_its_own_field(tmp_path):
    store = LocalStore(tmp_path, True)
    land = landscape.Landscape(topics.load(store))
    url = "https://example.com/many"
    store.put(sourced.KEY, json.dumps({"version": sourced.VERSION, "reports": {url: {"groups": ["APT28", "Turla"], "victims": {"Turla": {"health": "Turla hit a hospital."}}, "sectors": [], "ttps": {}}}}).encode())
    row = {"id": "x", "date": "2026-12-20", "source": "S", "url": url, "title": "", "groups": ["APT28", "Turla"], "tools": [], "run": "", "victims": {}}
    table = {g["group"]: g["hits"] for g in land.table(sourced.add_to([row], store), NOW)}
    assert table["Turla"] == ["health"] and table["APT28"] == []
