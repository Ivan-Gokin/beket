"""The data branch, against a real git remote on disk."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / ".github" / "data.sh"
pytestmark = pytest.mark.skipif(not shutil.which("git") or os.name == "nt", reason="needs git and bash")


class Remote:
    def __init__(self, root):
        self.root, self.repo = root, root / "remote.git"
        subprocess.run(["git", "init", "-q", "--bare", self.repo], check=True)
        (root / "bin").mkdir()
        self.private("true")

    def private(self, answer):
        gh = self.root / "bin" / "gh"
        gh.write_text(f"#!/bin/sh\necho {answer}\n")
        gh.chmod(0o755)

    def do(self, job, what, remote=None):
        """Each job is a runner with its own disk."""
        folder = self.root / job
        folder.mkdir(exist_ok=True)
        env = {**os.environ, "PATH": f"{self.root / 'bin'}:{os.environ['PATH']}", "DATA_REMOTE": str(remote or self.repo), "GITHUB_REPOSITORY": "me/cti",
               "GH_TOKEN": "s3cret", "DATA_WAIT": "0", "GIT_CONFIG_GLOBAL": "/dev/null"}
        done = subprocess.run(["bash", SCRIPT, what], cwd=folder, env=env, capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr

    def run(self, job, *files, drop=()):
        assert self.do(job, "load")[0] == 0
        for name in files:
            self.write(job, name)
        for name in drop:
            (self.root / job / "data" / name).unlink()
        code, out = self.do(job, "save")
        assert code == 0, out

    def write(self, job, name, text="x"):
        path = self.root / job / "data" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def git(self, *args):
        return subprocess.run(["git", "-C", self.repo, *args], check=True, capture_output=True, text=True).stdout.split()

    def files(self):
        return self.git("ls-tree", "-r", "--name-only", "data")


@pytest.fixture
def remote(tmp_path):
    return Remote(tmp_path)


def test_data_survives_between_runs(remote):
    remote.run("one", "state/state.json", "raw/a.jsonl")
    remote.run("two", "raw/b.jsonl", drop=["raw/a.jsonl"])
    assert remote.files() == ["raw/b.jsonl", "state/state.json"] and len(remote.git("rev-list", "data")) == 2
    remote.run("three")
    assert len(remote.git("rev-list", "data")) == 2          # nothing new, nothing saved
    assert "s3cret" not in (remote.root / "one/data/.git/config").read_text()


def test_history_restarts_and_forgets_deleted_files(remote):
    remote.run("r0", "raw/old.jsonl", "keep.json")
    remote.run("r1", "raw/1", drop=["raw/old.jsonl"])
    for n in range(2, 13):
        remote.run(f"r{n}", f"raw/{n}")
    assert len(remote.git("rev-list", "data")) == 13
    remote.run("r13", "raw/13")
    assert len(remote.git("rev-list", "data")) == 1 and "raw/old.jsonl" not in " ".join(remote.git("rev-list", "--objects", "data"))
    assert len(remote.files()) == 14
    remote.run("r14", "raw/14")
    assert len(remote.git("rev-list", "data")) == 2 and len(remote.files()) == 15


@pytest.mark.parametrize("before", [0, 2, 12])
def test_two_jobs_saving_at_once_lose_nothing(remote, before):
    for n in range(before):
        remote.run(f"r{n}", f"raw/{n}", "inbox/waiting.json", "state/state.json")
        remote.write(f"r{n}", "state/state.json", str(n))
    assert remote.do("collect", "load")[0] == remote.do("report", "load")[0] == 0
    remote.write("collect", "state/state.json", "new")
    remote.write("collect", "raw/new")
    if before:
        (remote.root / "collect/data/inbox/waiting.json").unlink()
    remote.write("report", "inbox/added.json")
    for job in ("report", "collect"):
        code, out = remote.do(job, "save")
        assert code == 0, out
    assert {"inbox/added.json", "raw/new", "state/state.json"} <= set(remote.files()) and "inbox/waiting.json" not in remote.files()
    assert remote.git("show", "data:state/state.json") == ["new"]


def test_a_public_repo_is_announced_to_the_program(remote, monkeypatch):
    for n, answer in enumerate(("true", "false", "unknown", "")):
        monkeypatch.setenv("GITHUB_ENV", str(remote.root / f"env{n}"))
        remote.private(answer)
        assert remote.do(f"job{n}", "load")[0] == 0
        told = (remote.root / f"env{n}").read_text() if (remote.root / f"env{n}").exists() else ""
        assert told == ("" if answer == "true" else "CTI_PUBLIC=1\n"), answer        # only a clear yes counts as private


def test_history_can_restart_at_once(remote, monkeypatch):
    remote.run("one", "raw/text.jsonl", "keep.json")
    monkeypatch.setenv("RESTART", "1")
    remote.run("two", drop=["raw/text.jsonl"])
    assert len(remote.git("rev-list", "data")) == 1 and "raw/text.jsonl" not in " ".join(remote.git("rev-list", "--objects", "data")) and remote.files() == ["keep.json"]


def test_an_unreachable_remote_is_not_a_first_run(remote):
    code, out = remote.do("lost", "load", remote.root / "gone.git")
    assert code == 1 and "Could not read" in out and not (remote.root / "lost/data").exists()
    assert remote.do("lost2", "load")[0] == 0
    remote.write("lost2", "a")
    shutil.rmtree(remote.repo)
    assert remote.do("lost2", "save")[0] == 1
