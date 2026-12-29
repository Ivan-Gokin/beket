"""Makes a fresh copy the property of whoever copied it: what the first owner approved, set and published goes, and the addresses point to the new repository.

It touches the my_ files, the bulletins and the addresses in method.yaml, and nothing else. The shared lists stay as a starting point."""
import re

from .bulletin import FOLDER
from .content import CONTENT, read

REPO = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?/[A-Za-z0-9._-]+")


def start(repo, folder=CONTENT):
    """[what was changed]. Stops if this repository is already the owner's own."""
    if not REPO.fullmatch(repo):
        raise SystemExit("Name your repository like this: owner/name")
    path = folder / "method.yaml"
    old = (read("method.yaml", folder)["pipeline"].get("repo") or "").rstrip("/")
    new = f"https://github.com/{repo}"
    if old.casefold() == new.casefold():
        raise SystemExit(f"{repo} is already set up as your own copy. Nothing was changed")
    done = []
    if old:
        path.write_text(re.sub(re.escape(old) + r"(?=[\"'/])", new, path.read_text("utf-8")), "utf-8")
        done.append(f"method.yaml: addresses lead to {new}")
    for mine in sorted(folder.glob("my_*")):
        lines = mine.read_text("utf-8").splitlines(keepends=True)
        kept = [line for line in lines if line.startswith("#") or not line.strip()]
        if kept != lines:
            mine.write_text("".join(kept), "utf-8")
            done.append(f"{mine.name}: the first owner's settings are out, the explanations stay")
    issues = sorted((folder / FOLDER).glob("*.md")) if (folder / FOLDER).is_dir() else []
    for issue in issues:
        issue.unlink()
    if issues:
        done.append(f"{FOLDER}: the first owner's issues are out, files: {len(issues)}")
    return done
