"""Which reports are about your topics, and which group a name belongs to. Fixed rules, no AI.

Group names come from the MISP project's public list, refreshed by the normal run. The last good copy stays in the
data, so a failed download changes nothing. content/groups.yaml and content/my_groups.yaml correct and extend it.
"""
import json
import re

import yaml

from .content import CONTENT, PLACE

KEY = "reference/groups.json"
OPENING = 1500          # characters: what a report says first is what it is about
REPEATED = 3            # a name this frequent counts wherever it stands
MAX_CHARS = 400_000
MIN_GROUPS = 300        # the real list has over a thousand; a much shorter one is broken
TOKEN = re.compile(r"\w(?:[\w.]*\w)?")       # hyphens split, so "Name-linked" is found
NUMBERED = re.compile(r"(APT|FIN|TA)-?(\d+)")
EXPLAINED = re.compile(rf"({PLACE.numbers.pattern})\s*\(([^()]{{3,250}})\)")       # a number with a note in brackets


def parse_misp(body):
    """[{name, also, country}] from MISP's threat-actor list, or ValueError if it doesn't look right."""
    try:
        rows = [{"name": v["value"], "also": sorted(set(v.get("meta", {}).get("synonyms") or [])),
                 "country": v.get("meta", {}).get("country")} for v in json.loads(body)["values"]]
    except (KeyError, TypeError, AttributeError):
        raise ValueError("unexpected format") from None
    if len(rows) < MIN_GROUPS or not all(isinstance(r["name"], str) for r in rows):
        raise ValueError("the list is far too short")
    return rows


def is_distinct(name):
    """Many group names are ordinary words (an animal, a mountain, Group 100). Those match only if a config file lists them."""
    if re.fullmatch(r"(Group|Team|Operation) ?\d*|SIG\d+", name, re.I) or len(name) < 4:
        return False
    return bool(re.search(r"\d", name) or re.search(r"[a-z][A-Z]", name) or len(name.split()) > 1)


def load_rules(folder=CONTENT):
    def read(name):
        path = folder / name
        try:
            data = (yaml.safe_load(path.read_text("utf-8")) if path.is_file() else None) or []
        except yaml.YAMLError as err:
            raise SystemExit(f"{name} is not valid YAML: {err}") from None
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise SystemExit(f"{name} must be a list of entries")
        return data

    extra = read("groups.yaml") + read("my_groups.yaml")
    topics = read("my_topics.yaml") or read("topics.yaml")
    for r in extra:
        if set(r) - {"name", "also", "country"} or not isinstance(r.get("name"), str) or not _words(r.get("also", [])):
            raise SystemExit(f"groups: an entry needs a name, and may have \"also\" (a list) and \"country\": {r}")
    for t in topics:
        rules = [t[k] for k in ("words", "countries", "groups") if k in t]
        if set(t) - {"topic", "words", "countries", "groups"} or not isinstance(t.get("topic"), str) or not rules or not all(r and _words(r) for r in rules):
            raise SystemExit(f"topics: an entry needs a topic, and a list of words, countries or groups: {t}")
    return extra, topics


def _words(value):
    return isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value)


class Rules:
    def __init__(self, groups, extra, topics):
        self.countries, self.names, self.longest = {}, {}, 0
        for g in groups or []:
            self.countries[g["name"]] = g["country"]
            for name in (g["name"], *g["also"]):
                if is_distinct(name):
                    self._add(name, g["name"])
        fixed = {}
        for g in extra:                                 # these win over the list
            if "country" in g:
                self.countries[g["name"]] = None if g["country"] == "none" else g["country"]
            self.countries.setdefault(g["name"], None)
            for name in (g["name"], *g.get("also", [])):
                fixed.setdefault(_key(name), (name, g["name"]))
        for key in fixed:
            self.names.pop(key, None)
        for name, group in fixed.values():
            self._add(name, group)
        self.starts = {TOKEN.match(k)[0] for k in self.names if TOKEN.match(k)}
        self.topics = [(t["topic"], set(t.get("countries") or []), {_key(g) for g in t.get("groups") or []},
                        re.compile(r"(?<!\w)(?:" + "|".join(re.escape(w) for w in t["words"]) + ")", re.I) if t.get("words") else None)
                       for t in topics]

    def _add(self, name, group):
        forms = {name, name.upper(), name.title()}
        if m := NUMBERED.fullmatch(name):
            forms |= {f"{m[1]} {m[2]}", f"{m[1]}-{m[2]}"}
        for form in forms:
            parts = list(TOKEN.finditer(form))          # from the first letter to the last, as in a text
            if not parts:
                continue
            form = " ".join(form[parts[0].start():parts[-1].end()].split())
            self.longest = max(self.longest, len(parts))
            self.names.setdefault(_key(form), {}).setdefault(group, set()).add(form)

    def groups_in(self, text):
        """{group: [positions]}. A name that the list gives to several groups stands for itself."""
        found, tokens = {}, list(TOKEN.finditer(text))
        n = 0
        while n < len(tokens):
            sizes = range(min(self.longest, len(tokens) - n), 0, -1) if tokens[n][0].casefold() in self.starts else ()
            for size in sizes:
                written = text[tokens[n].start():tokens[n + size - 1].end()]
                hits = [g for g, forms in self.names.get(_key(written), {}).items() if " ".join(written.split()) in forms]
                if hits:
                    group = hits[0] if len(hits) == 1 else " ".join(written.split())
                    if len(hits) > 1:
                        lands = {self.countries.get(g) for g in hits}
                        self.countries.setdefault(group, lands.pop() if len(lands) == 1 else None)
                    found.setdefault(group, []).append(tokens[n].start())
                    n += size - 1
                    break
            else:
                if m := PLACE.number.match(text, tokens[n].start()):     # a number no list knows
                    found.setdefault(m[0], []).append(m.start())
            n += 1
        return found

    def about(self, title, text):
        """(groups, topics) that a report is about, not merely mentions."""
        whole = f"{title}\n{text}"[:MAX_CHARS]
        near = len(title) + 1 + OPENING

        def central(at):
            return bool(at) and (min(at) < near or len(at) >= REPEATED)

        groups = sorted(g for g, at in self.groups_in(whole).items() if central(at))
        lands, keys = {self.countries.get(g) for g in groups}, {_key(g) for g in groups}
        topics = [name for name, countries, named, words in self.topics
                  if lands & countries or keys & named or (words and central([m.start() for m in words.finditer(whole)]))]
        return groups, topics

    def aliases_to_check(self, text):
        """[(cluster number, group)] where a report explains an unlisted number in brackets."""
        out = []
        for m in EXPLAINED.finditer(text):
            if _key(m[1]) not in self.names:
                out += [(m[1], g) for g in list(self.groups_in(m[2]))[:1]]
        return sorted(set(out))


def _key(name):
    return " ".join(name.split()).casefold()


def directory(store, folder=CONTENT, more=()):
    """[{name, also, country, own}]: every known group with all its names. Our corrections win, and "own" marks the groups they concern.
    more: [(name, [other names])] from the landscape and the clusters, added unless a correction has them already."""
    extra, _ = load_rules(folder)
    taken = {_key(n) for g in extra for n in (g["name"], *g.get("also", []))}
    extra = extra + [{"name": name, "also": list(also)} for name, also in dict(more).items() if not taken & {_key(n) for n in (name, *also)}]
    fixed, out = {}, {}
    for g in extra:
        for name in (g["name"], *g.get("also", [])):
            fixed.setdefault(_key(name), g["name"])
        entry = out.setdefault(_key(g["name"]), {"name": g["name"], "also": {}, "country": "", "own": True})
        if g.get("country", "none") != "none":
            entry["country"] = g["country"]
        entry["also"].update({_key(n): n for n in g.get("also", [])})
    closed = {_key(g["name"]) for g in extra if g.get("country") == "none"}
    for g in saved_groups(store) or []:
        main = fixed.get(_key(g["name"]), g["name"])
        entry = out.setdefault(_key(main), {"name": main, "also": {}, "country": "", "own": False})
        if _key(main) not in closed:
            entry["country"] = entry["country"] or g["country"] or ""
        for n in (g["name"], *g["also"]):
            if fixed.get(_key(n), main) == main:        # a name that we give to another group moves there
                entry["also"].setdefault(_key(n), n)
    for key, entry in out.items():
        entry["also"].pop(key, None)
        entry["also"] = sorted(entry["also"].values(), key=str.casefold)
    return sorted(out.values(), key=lambda e: e["name"].casefold())


def saved_groups(store):
    """The last good copy, or None if there is none that can be read."""
    try:
        return json.loads(store.get(KEY) or b"") or None
    except ValueError:
        return None


def load(store, folder=CONTENT):
    return Rules(saved_groups(store), *load_rules(folder))
