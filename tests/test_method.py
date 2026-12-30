"""The pages that show how the programme is built. They come from the files that the program works by, and stay hidden until approved."""
import csv
import io
import json
import re
import shutil
import zipfile

import pytest
import yaml

from cti import content, girs, method, site, sources, topics
from test_landscape import store  # noqa: F401
from test_site import NOW


def build(store, folder):
    return site.Site(store, topics.load(store, folder), NOW, folder=folder).files()


@pytest.fixture
def folder(tmp_path):
    shutil.copytree(content.CONTENT, tmp_path / "content", ignore=shutil.ignore_patterns("bulletins"))
    (tmp_path / "content" / "my_site.yaml").write_text("")
    return tmp_path / "content"


def approve(folder, *parts):
    (folder / "my_site.yaml").write_text("pages: {" + ", ".join(f"{p}: 2026-12-29" for p in parts or method.PARTS) + "}")


def test_each_part_needs_its_own_approval(store, folder):  # noqa: F811
    chapters = ["book", "foreword", "planning", "collecting", "processing", "analysis", "release", "feedback", "appendix"]
    hidden = {f"{p}.html" for p in (*chapters, *method.PARTS)} | {f"data/{p}.csv" for p in method.PARTS}      # not every part has a table
    files = build(store, folder)
    assert not hidden & set(files) and "TLP" not in files["index.html"]
    approve(folder, "products")
    files = build(store, folder)
    assert hidden & set(files) == {"planning.html", "products.html", "data/products.csv"}
    page = files["en/planning.html"]
    assert 'href="planning.html"' in files["index.html"] and "<h2>Software we watch</h2>" in page and "id=follow" in page
    assert not any(x in page for x in ("Requirements make", "id=requirements", "How it is done here", "sources.html", "book.html", "class=\"tabs\""))


def test_the_book_shows_what_the_program_uses(store, folder):  # noqa: F811
    approve(folder)
    (folder / "my_sources.yaml").write_text("- {id: trendmicro, enabled: false}\n- {id: synaptic, grade: B}")
    files = build(store, folder)
    listed = files["en/collecting.html"]
    assert "Trend Micro Research" not in listed and "BleepingComputer" not in listed and re.search(r'>Synaptic Security</a></th><td[^>]*><span class="rate">B<', listed)
    rows = list(csv.DictReader(io.StringIO(files["data/sources.csv"].lstrip("\ufeff"))))
    assert len(rows) == len(sources.load_config(folder)[0]) and {r["grade"] for r in rows if r["kind"] == "team"} == {"A"}
    assert f"reads {len(rows)} public sources" in listed and "{" not in listed.partition('class="flow"')[2].partition("</ol>")[0]
    needs = girs.Requirements(folder)
    for lang, say in (("en/", str), ("", site.language.load("uk", folder))):
        page = files[lang + "planning.html"]
        assert all(site._(say(p["question"])) in page for g in needs.girs for p in g["parts"])
    assert "Not in the bulletin" not in files["en/planning.html"] and "Forti*" not in files["en/planning.html"]
    kinds = yaml.safe_load((folder / "products.yaml").read_text("utf-8"))
    (folder / "products.yaml").write_text(yaml.safe_dump([{k: v for k, v in c.items() if (c["key"], k) != ("apps", "bulletin")} for c in kinds]))
    inside, outside = build(store, folder)["en/planning.html"].split('<h3 class="part">Not in the bulletin</h3>')
    assert [n in inside for n in ("Mail servers", "Office telephony", "Everyday programs")] == [True, True, False] and "Everyday programs" in outside
    assert 'href="release.html#tlp">TLP:CLEAR' in files["en/index.html"] and "TLP:AMBER+STRICT" in files["release.html"]


def test_the_steps_link_to_what_is_there(store, folder):  # noqa: F811
    approve(folder, "pipeline", "sources")
    files = build(store, folder)
    assert 'href="collecting.html#sources"' in files["en/collecting.html"] and "#requirements" not in files["en/planning.html"] and "/blob/main/content/girs.yaml" in files["en/planning.html"]
    assert "Admiralty scale" in files["en/collecting.html"] and "#scales" not in files["en/collecting.html"] + files["en/release.html"]           # words without a link, since the scales aren't approved
    assert files["en/index.html"].count('href="book.html"') == 3           # the menu, "About the project" and the title of the method


def test_a_skill_can_be_downloaded(store, folder):  # noqa: F811
    assert not any(p.endswith(".zip") for p in build(store, folder))
    approve(folder, "pipeline")
    files = build(store, folder)
    with zipfile.ZipFile(io.BytesIO(files["data/cti-bulletin.zip"])) as z:
        assert z.namelist() == ["cti-bulletin/SKILL.md", "cti-bulletin/references/format.md"]
        text = z.read("cti-bulletin/SKILL.md").decode()
    head = yaml.safe_load(text.split("---")[1])
    assert head["name"] == "cti-bulletin" and len(head["description"]) < 1024 and "references/format.md" in text
    assert 'href="../data/cti-bulletin.zip"' in files["en/analysis.html"] and 'href="data/cti-bulletin.zip"' in files["analysis.html"] and files["data/cti-bulletin.zip"] == build(store, folder)["data/cti-bulletin.zip"]


SKILLS = [p.parent for p in sorted((content.ENGINE / "skills").glob("*/SKILL.md"))]


@pytest.mark.parametrize("skill", SKILLS, ids=lambda p: p.name)
def test_skills_have_one_shape(skill):
    """skills/README.md describes it."""
    text = (skill / "SKILL.md").read_text("utf-8")
    _none, head, body = text.split("---\n", 2)
    head = yaml.safe_load(head)
    assert set(head) == {"name", "description"} and head["name"] == skill.name and re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", skill.name) and len(skill.name) <= 64
    assert 200 < len(head["description"]) <= 1024 and "Use it when" in head["description"] and "Українською" in head["description"] and not set("<>") & set(head["description"])
    assert re.findall(r"(?m)^## (.+)$", body) == ["What you need", "What you deliver", "Steps", "Rules that must hold", "Before you finish"] and len(text.splitlines()) < 500
    beside = {p.relative_to(skill).as_posix() for p in skill.rglob("*") if p.is_file()} - {"SKILL.md"}
    assert set(re.findall(r"`(references/[^`]+)`", body)) == beside, "every file beside it is named, and every named file is there"
    assert re.search(r"(?m)^\| `name` ", (skill.parent / "README.md").read_text("utf-8"))


def test_the_skills_on_the_page_are_the_ones_in_the_folder():
    listed = {s["folder"] for s in method.load(content.CONTENT)["skills"]["list"] if s.get("folder")}
    assert listed == {p.name for p in SKILLS} and len(SKILLS) >= 3
    market, plugin = (json.loads((content.ENGINE / ".claude-plugin" / f"{n}.json").read_text("utf-8")) for n in ("marketplace", "plugin"))
    assert market["plugins"][0]["name"] == plugin["name"] and f"{plugin['name']}@{market['name']}" in (content.ENGINE / "skills" / "README.md").read_text("utf-8")


def test_every_source_has_a_name_and_a_page():
    for s in sources.load_config()[0]:
        assert s.get("name") and method.home(s).startswith("https://"), s["id"]
        assert not re.search(r"\.(rss|xml|json)$|/feed/?$", method.home(s)), s["id"]


def test_one_publisher_has_one_channel():
    used = sources.load_config()[0]
    names = [s["name"].split(",")[0] for s in used if s["kind"] in ("rss", "page")]
    assert len(names) == len(set(names)) and sum(s.get("section") == "news" for s in used) == 1
    hosts = [h for s in used if s.get("section") in ("alerts", "research", "news") for h in s["hosts"]]
    assert len(hosts) == len(set(hosts))


def test_a_copy_can_do_without_these_pages(store, folder):  # noqa: F811
    (folder / "method.yaml").unlink()
    assert not {"requirements.html", "book.html"} & set(site.Site(store, topics.load(store, folder), NOW, True, folder).files())


@pytest.mark.parametrize("change", [lambda d: d.pop("sources"), lambda d: d["products"]["title"].pop("uk"), lambda d: d["scales"]["letters"].pop("E"), lambda d: d["requirements"]["how"][0]["en"].pop(),
                                    lambda d: d["scales"]["tlp"].update(ours="TLP:WHITE"), lambda d: d["scales"].pop("tlp"), lambda d: d["pipeline"]["steps"][0].update(see=["content/no.yaml"]), lambda d: d["pipeline"]["steps"][0].update(by=["magic"]), lambda d: d["pipeline"].pop("steps"),
                                    lambda d: d["collection"]["ways"][0]["uk"].pop(), lambda d: d["collection"]["words"][0].pop("links"), lambda d: d["products"]["follow"]["steps"][-1]["uk"].pop(), lambda d: d["cycle"]["phases"][0].update(key="book")])
def test_mistakes_in_method_yaml_are_explained(folder, change):
    data = yaml.safe_load((folder / "method.yaml").read_text("utf-8"))
    change(data)
    (folder / "method.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), "utf-8")
    with pytest.raises(SystemExit, match="method.yaml"):
        method.load(folder)
