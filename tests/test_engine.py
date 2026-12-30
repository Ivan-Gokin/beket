"""The engine and the content stay apart: no facts in the engine, no missing text in the content, and another country needs no change in the program."""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from cti import clusters, content, knowledge, language, landscape, method, relations, site

ENGINE = [p for p in [*(content.ENGINE / "cti").glob("*.py"), *(content.ENGINE / "site").glob("*.*"), *(content.ENGINE / ".github").rglob("*.*")] if p.is_file() and p.parent.name != "ISSUE_TEMPLATE"]        # GitHub wants the forms for readers there
LEFT = re.compile(r"ukrain|россі|russia|cert-ua|cert_ua\.|cert\.gov|uac-|\buac\b|freedonia", re.I)


def test_the_engine_holds_no_facts():
    names = {g["name"] for g in landscape.load_config()[1].values()} | {t for c in clusters.load()[1] for t in (*c["numbers"], *c["tools"])} | {r["from"] for r in relations.load()}
    names = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(n.rstrip("*")) for n in sorted(names, key=len, reverse=True) if len(n) > 3) + r")(?!\w)")
    assert len(ENGINE) > 25
    for path in ENGINE:
        text = path.read_text("utf-8")
        found = [m[0] for p in (LEFT, names, re.compile(r"[\u0400-\u04ff]+")) for m in p.finditer(text)]
        assert not found, f"{path.name} holds content: {found[:5]}"


def test_every_text_is_there_in_both_languages_and_used():
    texts = site.load_texts()["texts"]
    source = "".join((content.ENGINE / "cti" / f"{n}.py").read_text("utf-8") for n in ("site", "guide", "method", "front", "bulletin", "book"))
    used = set(re.findall(r"(?<!\w)(?:self\.)?t\([\"']([\w-]+)[\"'][,)]", source)) | {"aim-" + a for a in site.AIMS} | {"sure-" + s for s in ("high", "medium", "low")} \
        | {"link " + k for k in relations.KINDS if k != "none"} | {"back " + k for k in relations.KINDS if k != "none" and k not in relations.SAME} | {"name", "language", "site-readme", "for-you-brief", "for-you-campaigns", "stage-in", "stage-after"} \
        | {f"step-{k}" for k in (1, 2, 3, 4)} | {"base-" + p for p in ("names", "tools", "watch", "links", "reports", "techniques")} | {"known-gaps", "known-others", "known-nobody", "known-use"} | {f"letter-{x}" for x in "abcdef"} | {f"number-{x}" for x in "123456"} | {"level-" + x for x in knowledge.LEVELS} | {"cost-" + x for x in knowledge.COSTS}
    used |= {"base-" + p for p in ("book", "foreword", "appendix", "requirements", "products", "collection", "sources", "scales", "tlp")} | {"answer-" + x for x in ("partly", "no")} | {f"turn-{x}" for x in ("back", "again", "next")} | {"theme-light", "theme-dark", "book-tabs"} | {"skill-" + x for x in ("name", "what", "get")} | {f"sources-{g}{x}" for g in method.GROUPS for x in ("", "-note")} | {"products-in", "products-out", "products-in-note", "products-out-note", "req-decision", "req-test", "req-how", "products-how", "sources-how", "coll-how", "marks-more"} | {"by-" + w for w in method.WHO}
    used |= {"about-foreword", "about-appendix"} | {f"mark-{k}-means" for k in ("kev", "att", "poc")} | {f"how-{k}{x}" for k in ("rules", "person", "tracking") for x in ("", "-title")}
    assert used == set(texts), used ^ set(texts)
    same = {"new-ttp", "base-reports", "base-tlp"} & set(texts)
    for key, text in texts.items():
        assert not re.search(r"[\u0400-\u04ff]", text["en"]), key
        assert key in same or re.search(r"[\u0400-\u04ff]", text["uk"]), key


@pytest.mark.parametrize("change, why", [
    (lambda d: d["texts"]["rating"].pop("uk"), "rating needs a text for each"),
    (lambda d: d["texts"]["rating"].update(uk=" "), "rating needs a text for each"),
    (lambda d: d["texts"]["n-of-all"].update(uk="{n}"), "different marks"),
    (lambda d: d["counted"]["groups"].update(uk=["група"]), "counted, groups"),
])
def test_a_missing_text_stops_the_build(tmp_path, change, why):
    data = yaml.safe_load((content.CONTENT / "site.yaml").read_text("utf-8"))
    change(data)
    (tmp_path / "site.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), "utf-8")
    with pytest.raises(SystemExit, match=why):
        site.load_texts(tmp_path)


@pytest.mark.parametrize("name, text, why", [("place.yaml", "country: {code: FR}", "country needs"), ("rules.yaml", "flaw: ['(']", "flaw is not a valid"), ("rules.yaml", "flaw: x", "flaw must be a list")])
def test_mistakes_in_the_content_are_explained(tmp_path, name, text, why):
    (tmp_path / name).write_text(text, "utf-8")
    with pytest.raises(SystemExit, match=why):
        content.Place(tmp_path) if name == "place.yaml" else content.Words(tmp_path)("flaw")


@pytest.fixture
def freedonia(tmp_path):
    """Content for a country that doesn't exist, small enough to read."""
    folder = tmp_path / "content"
    folder.mkdir()
    put = lambda name, text: (folder / name).write_text(text, "utf-8")
    put("place.yaml", """country: {code: FR, name: Freedonia, adjective: Freedonian}
team: {name: CERT-FD, about: Its own API, language: en, hosts: [cert.fd.example], list: "https://cert.fd.example/{}", article: "https://cert.fd.example/a/{}", page: "https://cert.fd.example/p/{}",
  folder: cert_fd, report: 'FD#(\\d+)', report_name: "FD#{}", cluster: 'FDC-\\d{3}'}
""")
    shared = content.CONTENT
    put("rules.yaml", re.sub(r"Ukrain", "Freedoni", (shared / "rules.yaml").read_text("utf-8")))
    put("attack.yaml", (shared / "attack.yaml").read_text("utf-8"))
    put("ttps.yaml", (shared / "ttps.yaml").read_text("utf-8"))
    put("girs.yaml", """- {id: GIR-1, name: Attacks here, question: "Who attacks us?", parts: [{id: EEI-1.1, question: "Which groups?", answer: groups}]}
- {id: GIR-3, name: Flaws, question: "What to patch?", parts: [{id: EEI-3.1, question: "Exploited?", answer: kev}]}
- {id: GIR-2, name: Elsewhere, question: "What could come?", parts: [{id: EEI-2.1, question: "Suppliers?", answer: supply}]}
""")
    put("topics.yaml", "- {topic: Freedonia, words: [Freedoni]}")
    put("clusters.yaml", "families: {none: Nobody named}\nclusters: [{numbers: [FDC-001], name: Red Duck, family: none, seen: '2026-11', url: 'https://cert.fd.example/p/1'}]")
    put("landscape.yaml", """sectors: {any: Anyone}
groups: [{name: FDC-002, aim: mass, path: Letters by duck, hits: [any], ways: [duck]}]
reports: [{date: 2026-12-20, source: Duck Post, url: "https://duck.example/1", title: FDC-002 again, groups: [FDC-002], tools: [HONKER]}]
""")
    put("ways.yaml", """- {key: duck, stage: in, name: {en: By duck, uk: By duck UK}, signs: {en: Feathers, uk: Feathers UK}, check: {en: Count ducks, uk: Count ducks UK}, ttps: [T1566.001]}""")
    put("measures.yaml", "- {key: net, name: {en: A net, uk: A net UK}, how: {en: Hang it, uk: Hang it UK}, check: {en: Pull it, uk: Pull it UK}, ways: [duck], cost: time, attack: [M1017]}")
    put("tools.yaml", """kinds: {birds: {en: Birds, uk: Birds UK}}
tools: [{name: HONKER, kind: birds, what: {en: A goose, uk: A goose UK}, url: "https://duck.example/honker", by: Duck Post}]""")
    texts = site.load_texts()
    put("site.yaml", yaml.safe_dump({"texts": {k: {lang: f"[{lang}] {k} " + " ".join(site.MARKS.findall(t[lang])) for lang in t} for k, t in texts["texts"].items()},
                                     "counted": {k: {"en": ["one", "many"], "uk": ["1", "2", "5"]} for k in texts["counted"]}}))
    return folder


def test_another_country_needs_no_change_in_the_engine(tmp_path, freedonia):
    code = """
import datetime as d, sys
from pathlib import Path
from cti import __main__ as cli, brief, girs, landscape, site, topics
from cti.store import LocalStore
store, now = LocalStore(Path(sys.argv[1]) / "data", True), d.datetime(2026, 12, 27, 12, tzinfo=d.timezone.utc)
land, attacks, links, described = cli.write_landscape(store, now)
assert land.at_home("Hackers attack Freedonia's ministries", "") and not land.at_home("Hackers attack Ukraine", "")
assert land.read("FDC-003 targets Freedonian banks", "", False) == (["FDC-003"], [])
for lang in ("en", "uk"):
    store.put(f"brief/20261227T100000Z.{lang}.md", brief.to_markdown(brief.build(store, {"last_brief": "20261219T100000Z"}, "20261227T100000Z", girs.Requirements(), lang, land, attacks, described)).encode())
print(site.Site(store, topics.load(store), now, True).write(Path(sys.argv[1]) / "public"))
"""
    run = subprocess.run([sys.executable, "-c", code, str(tmp_path)], capture_output=True, text=True, cwd=content.ENGINE, env={**os.environ, "CTI_CONTENT": str(freedonia)})
    assert run.returncode == 0, run.stderr[-1500:]
    files = [p for p in tmp_path.rglob("*") if p.is_file() and p.suffix in (".html", ".md", ".csv", ".json", ".xml") and freedonia not in p.parents]
    whole = {p.relative_to(tmp_path).as_posix(): p.read_text("utf-8") for p in files}
    left = {k: m[0] for k, t in whole.items() if (m := re.search(r"ukrain|cert-ua|uac|russia|[\u0400-\u04ff]", t.replace("УКР", ""), re.I))}
    assert len(whole) > 15 and not left
    assert "Feathers UK" in whole["public/start.html"] and "HONKER" in whole["public/en/tools.html"] and "FDC-001" in whole["public/names.html"]
    assert "Letters by duck" in whole["public/groups.html"] and "FDC-001" in whole["public/en/groups.html"] and "Freedonia" in whole["data/landscape/landscape.md"]


def test_a_look_of_your_own(tmp_path):
    from cti import topics
    from cti.store import LocalStore
    from datetime import datetime, timezone
    folder = tmp_path / "content"
    shutil.copytree(content.CONTENT, folder, ignore=shutil.ignore_patterns("look", "bulletins"))
    build = lambda: site.Site(LocalStore(tmp_path / "data"), topics.load(LocalStore(tmp_path / "data")), datetime(2026, 12, 27, tzinfo=timezone.utc), True, folder).write(tmp_path / "public")
    build()
    page = lambda path: (tmp_path / "public" / path).read_text("utf-8")
    assert "look/" not in page("index.html") and 'id="theme"' not in page("index.html")
    (folder / "look").mkdir()
    (folder / "look" / "look.css").write_text("body{color:red}")
    (folder / "look" / "icon.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    build()
    assert page("look/look.css") == "body{color:red}" and 'href="look/look.css"' in page("index.html") and 'href="../look/icon.svg"' in page("en/index.html")
    assert 'id="theme"' not in page("index.html")           # one theme only, so there is nothing to switch
    (folder / "look" / "look.css").write_text(':root[data-theme="dark"]{color:#fff}')
    build()
    assert 'id="theme"' in page("en/index.html") and page("en/index.html").index("theme.js") < page("en/index.html").index("style.css")
    assert page("index.html").index("style.css") < page("index.html").index("look/look.css")
