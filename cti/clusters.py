"""The national team's clusters, sorted by who is behind them, and which tools point to which cluster. Fixed rules, no AI."""
import re

import yaml

from .content import CONTENT, PLACE

MONTH = r"\d{4}-(?:0[1-9]|1[0-2])"
SURE = ("high", "medium", "low", "")
KEYS = {"numbers", "name", "uk", "family", "sure", "seen", "tools", "public", "url", "reviewed"}


def _fold(name):
    return re.sub(r"[^\w]|_", "", name).casefold()


def load(folder=CONTENT):
    """({family: its name}, [cluster]). An entry in my_clusters.yaml changes the shared one that starts with the same number."""
    families, found = {}, {}
    for name in ("clusters.yaml", "my_clusters.yaml"):
        path = folder / name
        try:
            data = (yaml.safe_load(path.read_text("utf-8")) if path.is_file() else None) or {}
        except yaml.YAMLError as err:
            raise SystemExit(f"{name} is not valid YAML: {err}") from None
        if not isinstance(data, dict) or set(data) - {"families", "clusters"}:
            raise SystemExit(f"{name} takes families and clusters")
        families.update(data.get("families") or {})
        for c in data.get("clusters") or []:
            ids = c.get("numbers") if isinstance(c, dict) else None
            if not isinstance(ids, list) or not ids or not all(PLACE.number.fullmatch(str(i)) for i in ids):
                raise SystemExit(f"{name}: a cluster needs numbers, a list of the numbers that {PLACE.team} gives: {c}")
            c = {**found.get(ids[0], {}), **c}
            if set(c) - KEYS or not c.get("name") or c.get("family") not in families or c.get("sure", "") not in SURE or not str(c.get("url", "")).startswith("https://") \
                    or not re.fullmatch(r"(\d{4}(-\d\d)?)?", str(c.get("seen", ""))):
                raise SystemExit(f"{name}: a cluster needs a name, a family from the list, an https url, sure as high, medium or low, and seen as \"2026-10\": {c}")
            found[ids[0]] = c
    full = [{"uk": c["name"], "sure": "", "seen": "", "tools": [], "public": [], **c, "seen": str(c.get("seen", "")), "reviewed": str(c.get("reviewed", ""))} for c in found.values()]
    twice = {i for c in full for i in c["numbers"] if sum(i in x["numbers"] for x in full) > 1}
    if twice:
        raise SystemExit(f"clusters.yaml: {', '.join(sorted(twice))} stands in two clusters")
    return families, full


class Clusters:
    def __init__(self, rules, folder=CONTENT):
        self.families, self.all = load(folder)
        self.group = {c["numbers"][0]: next(iter(rules.groups_in(c["numbers"][0])), c["numbers"][0]) for c in self.all}      # the group's name for its number
        self.family = {}
        self.owner, shared = {}, {_fold(t) for c in self.all for t in c["public"]}
        for c in self.all:
            self.family.setdefault(self.group[c["numbers"][0]], c["family"])
            for tool in c["tools"]:
                self.owner.setdefault(_fold(tool.rstrip("*")) + "*" * tool.endswith("*"), set()).add(c["numbers"][0])
        self.owner = {tool: next(iter(ids)) for tool, ids in self.owner.items() if len(ids) == 1 and tool not in shared}
        self.names = [t for c in self.all for t in c["tools"] if not t.endswith("*")]

    def points_to(self, tool):
        """The only cluster known for this tool, or an empty string."""
        name = _fold(tool)
        return self.owner.get(name) or next((c for t, c in self.owner.items() if t.endswith("*") and name.startswith(t[:-1]) and name != t[:-1]), "")

    def hints(self, rows, known=()):
        """{(group or "", cluster's group): ([tools], report)}: reports that name a tool of another cluster. known: pairs a person has already linked."""
        out = {}
        for r in rows:
            if len(r["groups"]) > 1:        # it doesn't say who used what
                continue
            mine = r["groups"][0] if r["groups"] else ""
            for tool in r["tools"]:
                if (first := self.points_to(tool)) and (other := self.group[first]) != mine and tuple(sorted((mine, other))) not in known:
                    key = (mine, other) if mine else (f"{r['url']}", other)
                    out[key] = (sorted({*out.get(key, ([],))[0], tool}), r)
        return [(r["groups"][0] if r["groups"] else "", other, tools, r) for (_, other), (tools, r) in out.items()]

    def without_reports(self, table):
        """Clusters that the list of groups doesn't show, newest first within each family."""
        shown = {g["group"] for g in table}
        rest = [c for c in self.all if self.group[c["numbers"][0]] not in shown]
        order = list(self.families)
        return sorted(sorted(rest, key=lambda c: c["seen"], reverse=True), key=lambda c: order.index(c["family"]))
