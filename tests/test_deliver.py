"""Briefs through GitHub: the draft issue, the release, and the approval by label. gh is replaced by a script that writes down what it was asked."""
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import yaml

from cti import brief, content, deliver, language
from cti import __main__ as cli
from cti.store import LocalStore

RUN, ROOT = "20261228T051700Z", content.ENGINE
FLOWS = {n: yaml.safe_load((ROOT / ".github" / "workflows" / f"{n}.yml").read_text("utf-8")) for n in ("collect", "site")}
PAGE = {"title": "Weekly brief, 21 December 2026 to 28 December 2026", "open": "open", "sections": [("GIR-1: Attacks", "Who?", [("Which?", [
    ("@octocat broke in, see #12 and CERT-UA#777", "https://infosec.example/@someone/1"), ("A <!-- brief 20200101T000000Z --> trick", "https://github.com/some/repo/issues/5"), ("Plain", "https://github.com/some/repo")])])]}


@pytest.fixture
def store(tmp_path):
    s = LocalStore(tmp_path / "data")
    s.put(f"brief/{RUN}.en.md", brief.to_markdown(PAGE).encode())
    s.put(f"brief/{RUN}.uk.md", brief.to_markdown({**PAGE, "title": "Тижневий огляд, 21.12.2026 - 28.12.2026"}).encode())
    return s


def test_strangers_are_left_alone(store):
    for body in (deliver.draft(store, RUN, "me/copy", "uk")["body"], deliver.release(store, RUN, "me/copy")["body"]):
        assert not re.search(r"@octocat|#12|#777", body) and "@\u200boctocat" in body
        assert "(https://infosec.example/@someone/1)" in body                      # addresses still work
        assert "(https://redirect.github.com/some/repo/issues/5)" in body and "//github.com/some/repo/issues" not in body and "(https://github.com/some/repo)" in body


def test_the_draft(store):
    d = deliver.draft(store, RUN, "me/copy", "uk")
    assert d["title"] == "Чернетка: Тижневий огляд, 21.12.2026 - 28.12.2026" and d["labels"] == ["brief"]
    assert d["body"].startswith(f"<!-- brief {RUN} -->\n") and "`approved`" in d["body"] and d["body"].count("<!-- brief") == 1
    assert f"https://github.com/me/copy/blob/data/brief/{RUN}.check.md" in d["body"] and f"{RUN}.en.md" in d["body"]
    assert deliver.draft(store, RUN, "me/copy", "en")["title"].startswith("Draft: Weekly brief")
    with pytest.raises(SystemExit, match="no brief"):
        deliver.draft(store, "20250101T000000Z", "me/copy", "uk")
    with pytest.raises(SystemExit, match="no brief"):
        deliver.draft(store, "../state/state", "me/copy", "uk")


def test_a_long_brief_still_fits(store):
    long = {**PAGE, "sections": [("A", "", [("", [("слово " * 30, "https://a.example/x")] * 900)])]}
    for lang in language.LANGUAGES:
        store.put(f"brief/{RUN}.{lang}.md", brief.to_markdown(long).encode())
    d, r = deliver.draft(store, RUN, "me/copy", "uk"), deliver.release(store, RUN, "me/copy")
    assert len(d["body"]) <= 65_536 and d["body"].endswith(f"{RUN}.uk.md)") and len(r["body"]) <= 125_000 and f"{RUN}.en.md" in r["body"]


def test_the_release(store):
    r = deliver.release(store, RUN, "me/copy", "https://me.github.io/copy/")
    assert r["tag_name"] == "brief-2026-12-28" and r["name"].index("Тижневий") < r["name"].index("Weekly")
    assert "https://me.github.io/copy/brief-2026-12-28.html" in r["body"] and "https://me.github.io/copy/en/brief-2026-12-28.html" in r["body"]
    assert "github.io" not in deliver.release(store, RUN, "me/copy")["body"] and ".check" not in r["body"]


def test_every_phrase_has_its_translation():
    say = language.load("uk")
    for phrase in re.findall(r"_\((['\"])(.+?)\1\)", (ROOT / "cti" / "deliver.py").read_text("utf-8")):
        assert say(phrase[1]) != phrase[1], phrase[1]


@pytest.fixture
def github(store, tmp_path):
    """Runs deliver.sh with a gh that knows one open draft and, if told, a release."""
    tools, log = tmp_path / "bin", tmp_path / "calls"
    tools.mkdir()
    (tools / "python").write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
    (tools / "gh").write_text(f"""#!/usr/bin/env bash
body=; for ((i=1;i<=$#;i++)); do if [ "${{!i}}" = --input ]; then j=$((i+1)); body=$(cat "${{!j}}"); fi; done
printf '%s\\t%s\\n' "$*" "$body" >> "{log}"
case "$*" in
  *releases/tags/*) if [ -n "${{HAS:-}}" ]; then echo 5; else echo "HTTP 404" >&2; exit 1; fi;;
  *"/labels "*) exit 1;;
  *"/issues --input"*|*"issues?labels=brief"*) echo 41;;
esac
""")
    for f in tools.iterdir():
        f.chmod(0o755)

    def go(what, **more):
        log.write_text("")
        env = {**os.environ, "PATH": f"{tools}:{os.environ['PATH']}", "PYTHONPATH": str(ROOT), "CTI_LOCAL_DIR": str(store.root), "GITHUB_REPOSITORY": "me/copy", "RUN": RUN, **more}
        env.pop("GITHUB_ACTIONS", None)
        done = subprocess.run(["bash", str(ROOT / ".github" / "deliver.sh"), what], cwd=tmp_path, env=env, capture_output=True, text=True)
        return done, [line.split("\t") for line in log.read_text("utf-8").splitlines()]
    return go


needs_bash = pytest.mark.skipif(not shutil.which("bash") or os.name == "nt", reason="needs bash")


@needs_bash
def test_sending(github):
    done, calls = github("draft")
    assert done.returncode == 0, done.stderr
    sent = json.loads(next(b for c, b in calls if "/issues --input" in c))
    assert sent["labels"] == ["brief"] and any("issues/41/lock" in c for c, _ in calls) and "issues/41" in done.stdout
    done, calls = github("release")
    assert done.returncode == 0 and json.loads(calls[-1][1])["tag_name"] == "brief-2026-12-28" and "PATCH" not in calls[-1][0]
    assert "PATCH repos/me/copy/releases/5" in github("release", HAS="1")[1][-1][0]                    # approving twice changes the same release
    done, calls = github("close", RELEASED="yes", ADDRESS="https://me.github.io/copy")
    assert done.returncode == 0 and "state=closed" in calls[-1][0] and "releases/tag/brief-2026-12-28" in json.loads(calls[-2][1])["body"]
    assert f"brief {RUN} -->" in calls[0][0] and "github-actions[bot]" in calls[0][0]
    assert [c.split()[2] for c, _ in github("withdraw", HAS="1")[1][1:]] == ["DELETE", "DELETE"] and len(github("withdraw")[1]) == 1
    assert github("draft", RUN="x; echo hi")[0].returncode == 1


@needs_bash
def test_the_label_names_the_brief(tmp_path):
    """The step that reads the run out of the issue, as it stands in the workflow."""
    step = next(s for s in FLOWS["site"]["jobs"]["site"]["steps"] if s.get("id") == "approve")
    (tmp_path / "python").write_text('#!/bin/sh\necho "$@"\n')
    (tmp_path / "python").chmod(0o755)
    go = lambda text: subprocess.run(["bash", "-e", "-c", step["run"]], env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}", "ISSUE": text}, capture_output=True, text=True)
    assert go(f"<!-- brief {RUN} -->\r\nrest").stdout.strip() == f"-m cti approve {RUN}" and go("").stdout.strip() == "-m cti approve"
    assert go(f"words <!-- brief {RUN} -->").returncode == 1 and go("<!-- brief $(id) -->").returncode == 1


def test_who_can_approve_and_what_waits():
    site, collect = FLOWS["site"], FLOWS["collect"]
    rule = site["jobs"]["site"]["if"]
    assert "label.name == 'approved'" in rule and "issue.user.login == 'github-actions[bot]'" in rule
    assert site[True]["issues"] == {"types": ["labeled"]} and "approve-" in site["concurrency"]["group"]
    assert "private" in next(s for s in site["jobs"]["site"]["steps"] if s.get("id") == "release")["if"]
    assert collect["jobs"]["collect"]["steps"][-1]["if"] == "steps.collect.outputs.brief != ''" and collect["permissions"]["issues"] == "write"


def test_the_workflow_learns_which_brief(store, tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "open_store", lambda: store)
    monkeypatch.setenv("GITHUB_OUTPUT", str(tmp_path / "out"))
    cli.main(["approve", RUN])
    assert (tmp_path / "out").read_text() == f"brief={RUN}\n"


def test_an_extra_brief_leaves_the_weekly_one_whole(tmp_path):
    """A change of the day must not leave a brief of a day or two, and a normal week must not repeat the last one."""
    stamp = lambda d: f"{d:%Y%m%dT%H%M%SZ}"
    monday, s = datetime(2026, 12, 28, 5, 17, tzinfo=timezone.utc), LocalStore(tmp_path)
    since = lambda last: brief.week(s, brief.period({"last_brief": stamp(last) if last else ""}, stamp(monday)), stamp(monday))[1]
    assert since(monday - timedelta(days=1)) == stamp(monday - timedelta(days=7))
    for ago in (timedelta(days=6, hours=14), timedelta(days=7) - timedelta(minutes=9), timedelta(days=7, minutes=9), timedelta(days=16)):
        assert since(monday - ago) == stamp(monday - ago)
    assert since(None) == ""
