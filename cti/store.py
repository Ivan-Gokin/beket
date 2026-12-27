"""Where data lives: the folder "data". On GitHub it is a copy of the repo's "data" branch, see .github/data.sh."""
import os
from pathlib import Path


class LocalStore:
    def __init__(self, root, public=False):
        self.root = Path(root)
        self.public = public        # anyone can read it, so nobody else's texts may be put into it

    def put(self, key, data: bytes):
        path = self.root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)

    def get(self, key):
        path = self.root / key
        return path.read_bytes() if path.is_file() else None

    def delete(self, key):
        (self.root / key).unlink(missing_ok=True)

    def list(self, prefix):
        names = (p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())
        return sorted(n for n in names if n.startswith(prefix) and not n.startswith(".git/"))


def open_store(env=os.environ):
    root = Path(env.get("CTI_LOCAL_DIR", "data"))
    if env.get("GITHUB_ACTIONS") and not (root / ".git").exists():
        # A runner's disk disappears after the job, so never collect into a folder that won't be saved.
        raise SystemExit("The data branch is not loaded. Run .github/data.sh load first")
    return LocalStore(root, env.get("CTI_PUBLIC") == "1")
