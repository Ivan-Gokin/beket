"""A fresh copy must hold nothing that its new owner hasn't approved."""
import re
import shutil

import pytest

from cti import cleanup, content, girs, method, newcopy, site, topics
from test_landscape import store  # noqa: F401
from test_site import NOW


@pytest.fixture
def folder(tmp_path):
    shutil.copytree(content.CONTENT, tmp_path / "content")
    (tmp_path / "content" / "bulletins").mkdir(exist_ok=True)
    (tmp_path / "content" / "bulletins" / "2026-12-31.en.md").write_text("# x")
    (tmp_path / "content" / "my_landscape.yaml").write_text("# How it works\ngroups: [{name: Turla, reviewed: 2026-12-27}]\n")
    return tmp_path / "content"


def test_a_new_copy_starts_clean(store, folder):  # noqa: F811
    old = method.load(folder)["pipeline"]["repo"]
    done = newcopy.start("me/my-copy", folder)
    assert len(done) >= 3 and not list((folder / "bulletins").glob("*")) and (folder / "my_landscape.yaml").read_text() == "# How it works\n"
    assert old not in (folder / "method.yaml").read_text("utf-8") and method.load(folder)["pipeline"]["feedback"]["en"].startswith("https://github.com/me/my-copy/issues/")
    assert cleanup.wants_issue(folder) and girs.Requirements(folder).girs
    pages = site.Site(store, topics.load(store, folder), NOW, folder=folder)
    assert pages.empty() and {p for p in pages.files() if p.endswith(".html")} == {"index.html", "en/index.html"}
    for path in folder.glob("my_*"):
        assert all(line.startswith("#") or not line.strip() for line in path.read_text("utf-8").splitlines()), path.name
    with pytest.raises(SystemExit, match="already"):
        newcopy.start("Me/My-Copy", folder)


@pytest.mark.parametrize("name", ["", "me", "me/", "me/a b", "https://github.com/me/x", "me/x/y", "-me/x"])
def test_a_wrong_name_changes_nothing(folder, name):
    before = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
    with pytest.raises(SystemExit, match="owner/name"):
        newcopy.start(name, folder)
    assert before == {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def test_the_guide_for_a_copy_names_files_that_exist():
    text = (content.ENGINE / "docs" / "copy.md").read_text("utf-8")
    names = re.findall(r"`([a-z_]+\.(?:yaml|md))`", text)
    assert len(names) > 8 and all((content.CONTENT / n).is_file() for n in names)
    assert all((content.ENGINE / p).exists() for p in re.findall(r"`((?:content|skills|\.github)/[^`]*)`", text))
