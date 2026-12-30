"""The public site. Above all: nothing that a person hasn't approved may get into it."""
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from cti import team, girs, site, topics
from cti.__main__ import main
from cti.store import LocalStore
from test_landscape import store  # noqa: F401
from test_topics import BODY  # noqa: F401

NOW = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)
RUN = "20261227T051700Z"
BRIEF = """# Weekly brief, 20 December 2026 to 27 December 2026

## GIR-1: Attacks on Ukraine

Who attacks?

**EEI-1.1. Which clusters?**

- Acme \\<b\\>bold\\</b\\> group \\[x\\] [open](https://v.test/a?b=1&c=2)
- Nothing else
"""


@pytest.fixture
def folder(tmp_path):
    """The shipped settings, with nothing approved."""
    new = tmp_path / "config"
    shutil.copytree(girs.CONTENT, new, ignore=shutil.ignore_patterns("bulletins"))
    for name in ("my_landscape", "my_relations", "my_clusters", "my_site"):
        (new / f"{name}.yaml").write_text("")
    return new


@pytest.fixture
def full(store):  # noqa: F811
    """A store with briefs, a check list and a CERT-UA report whose text must stay private."""
    store.put(f"brief/{RUN}.en.md", BRIEF.encode())
    store.put(f"brief/{RUN}.uk.md", BRIEF.replace("Weekly brief", "Тижневий огляд").encode())
    store.put(f"brief/{RUN}.check.md", b"# For you to check\n\n- SECRET-CHECK 1.2.3.4\n")
    store.put("brief/links.csv", b"brief,requirement,published,source,title,url\n2026-12-27,GIR-3,2026-12-26,blog,Flaw in Acme,https://v.test/flaw\n2026-12-20,GIR-3,2026-12-19,blog,Older thing,https://v.test/older\n")
    team.add(store, [team.row(7, "UAC-0099: SECRETTOOL", "Private words of the report with 5.6.7.8 and UAC-0099", NOW)])
    return store


def build(store, folder, **more):  # noqa: F811
    return site.Site(store, topics.load(store), NOW, folder=folder, **more)


def test_nothing_approved_means_no_site(full, folder, tmp_path, monkeypatch, capsys):
    assert build(full, folder).empty()
    monkeypatch.setattr("cti.__main__.open_store", lambda: full)
    monkeypatch.setattr(site, "CONTENT", folder)
    real = site.Site
    monkeypatch.setattr(site, "Site", lambda *a, **k: real(*a, folder=folder, **k))
    main(["site", str(tmp_path / "out")])
    assert "Nothing is approved yet" in capsys.readouterr().out
    pages = sorted(p.relative_to(tmp_path / "out").as_posix() for p in (tmp_path / "out").rglob("*.html"))
    assert pages == ["en/index.html", "index.html"]          # the address opens, says what is going on, and shows nothing unapproved
    page = (tmp_path / "out" / "index.html").read_text("utf-8")
    assert "щойно їх перевірить людина" in page and not re.search(r"UAC-\d|Sandworm|lane axis", page) and "data/" not in page


def test_only_approved_lines_get_out(full, folder):
    (folder / "my_landscape.yaml").write_text("groups: [{name: Turla, reviewed: 2026-12-27}]\nelsewhere: [{name: Warlock, reviewed: 2026-12-27}]")
    (folder / "my_relations.yaml").write_text("- {from: Gamaredon Group, to: Turla, reviewed: 2026-12-27}")
    pages = build(full, folder).files()
    everything = "\n".join(pages.values())
    assert "Turla" in pages["groups.html"] and "Warlock" in pages["en/groups.html"] and "MSP360" not in everything
    for name in ("Sandworm", "UAC-0050", "UAC-0226", "Azalea", "GitPower", "GREYVIBE"):       # not approved
        assert name not in everything, name
    for private in ("SECRET", "Private words", "1.2.3.4", "5.6.7.8", "reports.html\"", "Weekly brief, 20", "v.test"):
        assert private not in everything, private
    assert "reports.html" not in pages and not any(p.startswith("brief-") for p in pages)
    assert [g["name"] for g in json.loads(pages["data/landscape.json"])["groups"]] == ["Turla"] and json.loads(pages["data/landscape.json"])["older"] == []
    assert len(pages["data/groups.csv"].splitlines()) == 2 and len(pages["data/links.csv"].splitlines()) == 2


def test_approving_a_brief(full, folder):
    with pytest.raises(SystemExit):
        site.approve(full, "20200101T000000Z")
    assert site.approve(full) == RUN
    pages = build(full, folder, address="https://me.github.io/s/").files()
    page = pages["en/brief-2026-12-27.html"]
    assert "Acme &lt;b&gt;bold&lt;/b&gt; group [x]" in page and 'href="https://v.test/a?b=1&amp;c=2"' in page and "<b>bold" not in page
    assert "Flaw in Acme" in pages["archive.html"] and "Older thing" not in pages["archive.html"]        # that brief wasn't approved
    assert "https://me.github.io/s/en/brief-2026-12-27.html" in pages["en/feed.xml"] and "SECRET" not in "".join(pages.values())
    site.approve(full, take_down=True)
    assert build(full, folder).empty()
    with pytest.raises(SystemExit):
        site.approve(full, take_down=True)


def test_a_preview_says_so_on_every_page(full, folder, tmp_path):
    site_ = build(full, folder, preview=True)
    site_.write(tmp_path / "p")
    pages = [p for p in (tmp_path / "p").rglob("*.html")]
    assert len(pages) == 52 and all("class=\"preview\"" in p.read_text("utf-8") for p in pages) and "Disallow: /" in (tmp_path / "p" / "robots.txt").read_text()
    assert "Private words" not in "".join(p.read_text("utf-8") for p in pages) and (tmp_path / "p" / "fonts" / "LICENSE").exists()


def test_every_link_leads_somewhere(full, folder, tmp_path):
    build(full, folder, preview=True).write(tmp_path / "p")
    for page in (tmp_path / "p").rglob("*.html"):
        text = page.read_text("utf-8")
        assert text.count("<h1>") == 1 and "None" not in re.sub(r"<[^>]+>", " ", text)
        for href in re.findall(r'(?:href|src)="([^"]+)"', text):
            if not href.startswith(("http", "#", "data:")):
                assert (to := page.parent / re.split("[#?]", href)[0]).exists(), (page.name, href)
                at = href.partition("#")[2]
                assert not at or re.search(rf'\bid="?{re.escape(at)}[" >]', to.read_text("utf-8")), (page.name, href)
        assert not re.search(r'<(?:script|link|img)[^>]+(?:src|href)="https?://', text.replace('rel="alternate"', ""))       # nothing is loaded from other sites


def test_all_ukrainian_wording_is_there(full, folder):
    page = re.sub(r"<[^>]+>", "|", build(full, folder, preview=True).files()["groups.html"])
    for english in ("through", "Information", "Russia", " and ", "Everyone", "Email"):
        assert english not in page.replace("From Russia with Love", "").replace("CredoMap and", ""), english


def test_old_pages_go_but_git_stays(full, folder, tmp_path):
    (tmp_path / "out" / ".git").mkdir(parents=True)
    (tmp_path / "out" / "old.html").write_text("x")
    (tmp_path / "out" / "CNAME").write_text("x.test")
    site.approve(full)
    build(full, folder).write(tmp_path / "out")
    assert not (tmp_path / "out" / "old.html").exists() and (tmp_path / "out" / ".git").is_dir() and (tmp_path / "out" / "CNAME").exists()


@pytest.mark.parametrize("bad", ["pages: {home: 2026-12-27}", "pages: {reports: yes}", "name: Site", "- x", "colour: red", "{"])
def test_wrong_settings_stop_the_build(folder, bad):
    (folder / "my_site.yaml").write_text(bad)
    with pytest.raises(SystemExit):
        site.settings(folder)


@pytest.mark.skipif(not shutil.which("git") or os.name == "nt", reason="needs git and bash")
def test_publishing(full, tmp_path):
    repo, job, script = tmp_path / "site.git", tmp_path / "job", Path(__file__).parent.parent / ".github" / "site.sh"
    git = lambda *a: subprocess.run(["git", *a], check=True, capture_output=True, text=True).stdout
    git("init", "-q", "--bare", str(repo))
    job.mkdir()
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "python").write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    (tmp_path / "bin" / "python").chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path / 'bin'}:{os.environ['PATH']}", "PYTHONPATH": str(script.parent.parent), "CTI_LOCAL_DIR": str(full.root), "GITHUB_REPOSITORY": "Me/cti",
           "SITE_REPO": "Me/site", "SITE_KEY": "k3y", "SITE_REMOTE": str(repo), "GIT_CONFIG_GLOBAL": "/dev/null"}
    env.pop("GITHUB_ACTIONS", None)
    go = lambda **more: subprocess.run(["bash", str(script)], cwd=job, env={**env, **more}, capture_output=True, text=True)
    off = go(SITE_KEY="")
    assert off.returncode == 0 and "isn't connected yet" in off.stdout
    assert go(SITE_REPO="me/CTI").returncode == 1                 # never into the private repo
    site.approve(full)
    first = go()
    assert first.returncode == 0 and "https://me.github.io/site" in first.stdout, first.stderr
    assert "brief-2026-12-27.html" in git("--git-dir", str(repo), "ls-tree", "--name-only", "main")
    again = go()
    assert "up to date" in again.stdout and git("--git-dir", str(repo), "rev-list", "--count", "main").strip() == "1"
    assert go(SITE_REMOTE=str(tmp_path / "nowhere")).returncode == 1
    assert "k3y" not in first.stdout + first.stderr


def test_every_relationship_has_a_rating_and_its_source(full, folder, tmp_path):
    def pages():
        build(full, folder).write(tmp_path / "out")
        return lambda name: (tmp_path / "out" / name).read_text("utf-8")

    (folder / "my_landscape.yaml").write_text("groups: [{name: Turla, reviewed: 2026-12-27}, {name: Gamaredon Group, reviewed: 2026-12-27}]")
    assert not build(full, folder).kin and pages()("groups.html").count("class=\"adm\"") == 2       # one mark each for who is behind them;         # an unapproved link is shown nowhere
    (folder / "my_relations.yaml").write_text("- {from: Gamaredon Group, to: Turla, reviewed: 2026-12-27}\n- {from: UAC-0024, to: UAC-0003 (Turla), reviewed: 2026-12-27}")
    for lang, gives, gets in (("en/", "Passes access to Turla", "Gets access from Gamaredon"), ("", "Передає доступ Turla", "Отримує доступ від Gamaredon")):
        for name in ("groups", "start"):
            page = pages()(f"{lang}{name}.html")
            for words in (gives, gets):
                assert re.search(re.escape(words) + r' <a class="adm" href="https://[^"]*eset[^"]*" title="[^"]+ESET[^"]+">\[B2\]</a>', page), (name, words)
            assert re.search(r'UAC-0024 <a class="adm" href="https://cert\.gov\.ua[^"]*" title="[^"]+">\[A2\]</a>', page)
    (folder / "my_relations.yaml").write_text("- {from: Gamaredon Group, to: Turla, rating: D5, reviewed: 2026-12-27}")
    page = pages()("en/groups.html")
    assert "[D5]</a>" in page and "Improbable" in page


def test_a_description_never_names_another_group():
    """A relationship said in passing would have no rating. It belongs in relations.yaml."""
    from cti import landscape
    rules = topics.Rules([], *topics.load_rules())
    for g in landscape.load_config()[1].values():
        for key in ("path", "note"):
            assert not set(rules.groups_in(g.get(key) or "")) - set(rules.groups_in(g["name"])) - {g["name"]}, (g["name"], g[key])
