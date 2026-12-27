"""The knowledge base: who is known under which names, which tools anyone can get, how attackers get in, and how to detect it. Fixed rules, no AI.

People write ways.yaml and tools.yaml. The names come from topics.py, and the detection rules from the public Sigma list, of which only links are kept."""
import json
import re
from collections import defaultdict

from . import language
from .content import CONTENT, WORDS, pattern, read

KEY = "reference/rules.json"
LEVELS = ("critical", "high", "medium")
MIN_RULES = 500         # the real list has over three thousand
STAGES = ("in", "after")
COSTS = ("time", "money")


def _both(value):
    return isinstance(value, dict) and set(value) == set(language.LANGUAGES) and all(isinstance(x, str) and x.strip() for x in value.values())


def load_ways(folder=CONTENT):
    """[way], how attackers get in and what they do next."""
    ways = read("ways.yaml", folder, list)
    for w in ways:
        if not isinstance(w, dict) or not {"key", "stage", "name", "signs", "check", "ttps"} <= set(w) or set(w) - {"key", "stage", "name", "signs", "check", "ttps", "use"} \
                or w["stage"] not in STAGES or not all(_both(w[k]) for k in ("name", "signs", "check")) or not isinstance(w["ttps"], list):
            raise SystemExit(f"ways.yaml: an entry needs key, stage (in or after), name, signs and check in both languages, and ttps: {w}")
    if len({w["key"] for w in ways}) < len(ways):
        raise SystemExit("ways.yaml: a key stands twice")
    return ways


def load_measures(folder=CONTENT):
    """[step], what a small organisation can do first."""
    steps, known = read("measures.yaml", folder, list), {w["key"] for w in load_ways(folder)}
    for m in steps:
        if not isinstance(m, dict) or not {"key", "name", "how", "check", "ways", "cost", "attack"} <= set(m) or set(m) - {"key", "name", "how", "check", "ways", "cost", "attack", "more", "counts", "basic", "use"} or m["cost"] not in COSTS \
                or not all(_both(m[k]) for k in ("name", "how", "check")) or not m["ways"] or not all(re.fullmatch(r"M\d{4}", a) for a in m["attack"]) or not all(str(x.get("url", "")).startswith("https://") and x.get("by") for x in m.get("more") or []):
            raise SystemExit(f"measures.yaml: a step needs key, name, how and check in both languages, ways, cost (time or money) and attack, a list of ATT&CK mitigations: {m}")
        if unknown := set(m["ways"]) - known:
            raise SystemExit(f"measures.yaml: {m['key']} names ways that ways.yaml doesn't describe: {', '.join(sorted(unknown))}")
    return steps


def load_tools(folder=CONTENT):
    """({kind: name}, [tool])"""
    data = read("tools.yaml", folder)
    kinds, tools = data.get("kinds") or {}, data.get("tools") or []
    for t in tools:
        if not isinstance(t, dict) or not {"name", "kind", "what", "url", "by"} <= set(t) or set(t) - {"name", "kind", "what", "url", "by", "also", "hunts", "common"} or t["kind"] not in kinds \
                or not _both(t["what"]) or not all(str(x.get("url", "")).startswith("https://") and x.get("by") for x in (t, *(t.get("hunts") or []))):
            raise SystemExit(f"tools.yaml: a tool needs a name, a kind from the list, what in both languages, by and an https url: {t}")
    if not all(_both(k) for k in kinds.values()):
        raise SystemExit("tools.yaml: each kind needs a name in both languages")
    return kinds, [{"also": [], "hunts": [], **t} for t in tools]



def check(groups, folder=CONTENT):
    """Stop on a mistake in the base, or on a way that nobody described."""
    known = {w["key"] for w in load_ways(folder)}
    load_tools(folder)
    load_measures(folder)
    for g in groups:
        if unknown := set(g.get("ways") or []) - known:
            raise SystemExit(f"landscape.yaml: {g['name']} has ways that ways.yaml doesn't describe: {', '.join(sorted(unknown))}")


def sector_words(short=False):
    """{field: its words}. short: with the short forms that count only in a sentence about victims."""
    words, more = WORDS.data.get("sectors") or {}, (WORDS.data.get("sectors_short") or {}) if short else {}
    if unknown := set(more) - set(words):
        raise SystemExit(f"rules.yaml: sectors_short names fields that sectors doesn't have: {', '.join(sorted(unknown))}")
    return {k: pattern("|".join(v + more.get(k, [])), f"rules.yaml, sectors, {k}", re.I) for k, v in words.items()}


SECTORS, VICTIM_SECTORS = sector_words(), sector_words(True)


def sectors_in(title, text, opening=1500):
    """The types of organisation that a report speaks of in its title or opening."""
    start = f"{title}\n{text[:opening]}"
    return [k for k, p in SECTORS.items() if p.search(start)]


# ---------- detection rules ----------

def parse_rules(body):
    """[{title, level, author, url, ttps, log, made}] from the MISP copy of the Sigma list. Only facts and links; the rules stay with their authors."""
    try:
        rows = []
        for v in json.loads(body)["values"]:
            m = v["meta"]
            url = next((r for r in m.get("refs") or [] if r.startswith("https://github.com/SigmaHQ/sigma/")), "")
            if m.get("level") in LEVELS and url:
                log = [x for x in (m.get("logsource.product"), m.get("logsource.category")) if x and x != "No established product" and x != "No established category"]
                rows.append({"title": v["value"], "level": m["level"], "author": m.get("author") or "", "url": url, "log": ", ".join(log), "made": m.get("creation_date") or "",
                             "ttps": sorted({t[7:].upper() for t in m.get("tags") or [] if re.fullmatch(r"attack\.t\d{4}(\.\d{3})?", t)})})
    except (KeyError, TypeError, AttributeError):
        raise ValueError("unexpected format") from None
    if len(rows) < MIN_RULES:
        raise ValueError("the list is far too short")
    return rows


def _loose(name):
    """Cobalt Strike, CobaltStrike and cobalt-strike are one name."""
    return r"[\s_-]*".join(re.escape(x) for x in re.split(r"[\s_-]+", name))


class Base:
    def __init__(self, store, techniques, folder=CONTENT):
        self.ways, (self.kinds, self.tools), self.techniques = load_ways(folder), load_tools(folder), techniques
        self.measures = load_measures(folder)
        if unknown := {t for w in self.ways for t in w["ttps"]} - set(techniques.names):
            raise SystemExit(f"ways.yaml: {', '.join(sorted(unknown))} is not in ttps.yaml")
        try:
            self.rules = json.loads(store.get(KEY) or b"[]")
        except ValueError:
            self.rules = []
        order = {level: n for n, level in enumerate(LEVELS)}
        self.rules.sort(key=lambda r: (order[r["level"]], r["title"].casefold()))
        self.by_ttp, self.by_tool = defaultdict(list), {}
        for r in self.rules:
            for t in r["ttps"]:
                self.by_ttp[t].append(r)
        for t in self.tools:
            names = re.compile(r"(?<!\w)(?:" + "|".join(_loose(n) for n in (t["name"], *t["also"])) + r")(?!\w)", re.I)
            self.by_tool[t["name"]] = [r for r in self.rules if names.search(r["title"])]

    def shown(self):
        """The rules for our tools and for the techniques of the ways in, each once: [(rule, tools, techniques)]."""
        wanted = {t for w in self.ways for t in w["ttps"]}
        tools = defaultdict(list)
        for name, rules in self.by_tool.items():
            for r in rules:
                tools[r["url"]].append(name)
        return [(r, tools.get(r["url"], []), [t for t in r["ttps"] if t in wanted]) for r in self.rules
                if r["url"] in tools or r["level"] != "medium" and wanted & set(r["ttps"])]
