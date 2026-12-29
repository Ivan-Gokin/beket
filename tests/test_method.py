"""The pages that show how the programme is built. They come from the files that the program works by, and stay hidden until approved."""
import csv
import io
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


def test_each_page_needs_its_own_approval(store, folder):  # noqa: F811
    hidden = [f"{p}.html" for p in method.PAGES] + [f"data/{p}.csv" for p in method.PAGES]      # not every page has a table
    files = build(store, folder)
    assert not set(hidden) & set(files) and "TLP" not in files["index.html"]
    (folder / "my_site.yaml").write_text("pages: {products: 2026-12-29}")
    files = build(store, folder)
    assert set(hidden) & set(files) == {"products.html", "data/products.csv"}
    assert 'href="products.html"' in files["index.html"] and "requirements.html" not in files["products.html"]


def test_the_pages_show_what_the_program_uses(store, folder):  # noqa: F811
    (folder / "my_site.yaml").write_text("pages: {" + ", ".join(f"{p}: 2026-12-29" for p in method.PAGES) + "}")
    (folder / "my_sources.yaml").write_text("- {id: bleepingcomputer, enabled: false}\n- {id: synaptic, grade: B}")
    files = build(store, folder)
    listed = files["en/sources.html"]
    assert "BleepingComputer" not in listed and re.search(r'>Synaptic Security</a></th><td[^>]*><span class="rate">B<', listed)
    rows = list(csv.DictReader(io.StringIO(files["data/sources.csv"].lstrip("\ufeff"))))
    assert len(rows) == len(sources.load_config(folder)[0]) and {r["grade"] for r in rows if r["kind"] == "team"} == {"A"}
    needs = girs.Requirements(folder)
    for lang, say in (("en/", str), ("", site.language.load("uk", folder))):
        page = files[lang + "requirements.html"]
        assert all(site._(say(p["question"])) in page for g in needs.girs for p in g["parts"])
    inside, outside = files["en/products.html"].split("<h2>Not in the bulletin</h2>")
    assert [n in inside for n in ("Mail servers", "Security systems", "Network devices", "Databases", "Operating systems", "Everyday programs")] == [True] * 5 + [False]
    assert "Everyday programs" in outside and "Forti*" not in inside
    assert 'href="scales.html#tlp">TLP:CLEAR' in files["en/index.html"] and "TLP:AMBER+STRICT" in files["scales.html"]


def test_the_pipeline_counts_and_links(store, folder):  # noqa: F811
    (folder / "my_site.yaml").write_text("pages: {pipeline: 2026-12-29, sources: 2026-12-29}")
    files = build(store, folder)
    page, n = files["en/pipeline.html"], len(sources.load_config(folder)[0])
    assert f"reads {n} public sources" in page and "{" not in page.partition('class="flow"')[2].partition("</ol>")[0]
    assert 'href="sources.html"' in page and 'href="requirements.html"' not in page and "/blob/main/content/girs.yaml" in page
    assert 'href="pipeline.html"><b>' in files["en/index.html"]


def test_a_skill_can_be_downloaded(store, folder):  # noqa: F811
    assert not any(p.endswith(".zip") for p in build(store, folder))
    (folder / "my_site.yaml").write_text("pages: {pipeline: 2026-12-29}")
    files = build(store, folder)
    with zipfile.ZipFile(io.BytesIO(files["data/cti-bulletin.zip"])) as z:
        assert z.namelist() == ["cti-bulletin/SKILL.md", "cti-bulletin/references/format.md"]
        text = z.read("cti-bulletin/SKILL.md").decode()
    head = yaml.safe_load(text.split("---")[1])
    assert head["name"] == "cti-bulletin" and len(head["description"]) < 1024 and "references/format.md" in text
    assert 'href="../data/cti-bulletin.zip"' in files["en/pipeline.html"] and 'href="data/cti-bulletin.zip"' in files["pipeline.html"] and files["data/cti-bulletin.zip"] == build(store, folder)["data/cti-bulletin.zip"]


def test_every_source_has_a_name_and_a_page():
    for s in sources.load_config()[0]:
        assert s.get("name") and method.home(s).startswith("https://"), s["id"]
        assert not re.search(r"\.(rss|xml|json)$|/feed/?$", method.home(s)), s["id"]


def test_a_copy_can_do_without_these_pages(store, folder):  # noqa: F811
    (folder / "method.yaml").unlink()
    assert "requirements.html" not in site.Site(store, topics.load(store, folder), NOW, True, folder).files()


@pytest.mark.parametrize("change", [lambda d: d.pop("sources"), lambda d: d["products"]["title"].pop("uk"), lambda d: d["scales"]["letters"].pop("E"), lambda d: d["requirements"]["how"][0]["en"].pop(),
                                    lambda d: d["scales"]["tlp"].update(ours="TLP:WHITE"), lambda d: d["scales"].pop("tlp"), lambda d: d["pipeline"]["steps"][0].update(see=["content/no.yaml"]), lambda d: d["pipeline"]["steps"][0].update(by=["magic"]), lambda d: d["pipeline"].pop("steps"),
                                    lambda d: d["collection"]["ways"][0]["uk"].pop(), lambda d: d["collection"]["words"][0].pop("links")])
def test_mistakes_in_method_yaml_are_explained(folder, change):
    data = yaml.safe_load((folder / "method.yaml").read_text("utf-8"))
    change(data)
    (folder / "method.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), "utf-8")
    with pytest.raises(SystemExit, match="method.yaml"):
        method.load(folder)
