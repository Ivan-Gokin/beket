"""Which intelligence requirement an item serves. Fixed rules, no AI. The weekly brief is built around the requirements."""
import re

import yaml

from .content import CONTENT, WORDS, read
from .topics import OPENING

# What the rules sort by. The words for each are in girs.yaml; flaws stand last, as in the bulletin
ATTACKS, ELSEWHERE, FLAWS = "GIR-1", "GIR-2", "GIR-3"

FLAW, SUPPLY, MASS, THREAT, PEOPLE, EXPLOIT, ABUSE, ATTACKED = (WORDS(name) for name in ("flaw", "supply", "mass", "threat", "people", "exploit", "abuse", "attacked"))
ENTRY = set(WORDS.plain("ways_in"))
ANSWERS = ("groups", "entry", "fresh", "people", "kev", "epss", "cves", "supply", "mass", "shared", "no", "partly")
CVE = re.compile(r"CVE-\d{4}-\d{4,}")


def load(folder=CONTENT):
    """(requirements, [(category name, pattern)] that count for GIR-3, first match wins, pattern of shared online services, names of the categories whose flaws go into the bulletin). No categories at all means that every flaw counts."""
    def read(name):
        path = folder / name
        try:
            return (yaml.safe_load(path.read_text("utf-8")) if path.is_file() else None) or None
        except yaml.YAMLError as err:
            raise SystemExit(f"{name} is not valid YAML: {err}") from None

    girs, mine = read("girs.yaml") or [], read("my_girs.yaml") or {}
    if not isinstance(mine, dict) or set(mine) - {"girs", "products", "categories"} or not all(isinstance(p, str) and p.strip() for p in mine.get("products") or []):
        raise SystemExit("my_girs.yaml takes girs, products and categories, and a product is a name")
    byid = {g["id"]: g for g in girs}
    for g in mine.get("girs") or []:
        if not isinstance(g, dict) or g.get("id") not in byid or set(g) - {"id", "name", "question", "decision", "parts"}:
            raise SystemExit(f"my_girs.yaml: an entry needs the id of one of {', '.join(byid)}, and may change name, question, decision and parts: {g}")
        byid[g["id"]].update(g)
    for g in girs:
        for p in g["parts"]:
            if not isinstance(p, dict) or not {"id", "question", "answer"} <= set(p) or p["answer"].partition(": ")[0] not in ANSWERS:
                raise SystemExit(f"{g['id']}: a part needs id, question, and answer as one of {', '.join(ANSWERS)}: {p}")
    kinds, switch = read("products.yaml") or [], mine.get("categories") or {}
    for c in kinds:
        if not isinstance(c, dict) or not {"key", "name", "words"} <= set(c) or set(c) - {"key", "name", "words", "also", "bulletin", "active"} or not all(isinstance(w, str) and w.strip("* ") for w in (*c["words"], *c.get("also", []))):
            raise SystemExit(f"products.yaml: a category needs key, name and words, and may have also, bulletin and active: {c}")
    if not isinstance(switch, dict) or set(switch) - {c["key"] for c in kinds} or not all(isinstance(v, bool) for v in switch.values()):
        raise SystemExit(f"my_girs.yaml: categories switches {', '.join(c['key'] for c in kinds)} to true or false")
    watched = [(c["name"], _any(c["words"] + c.get("also", []))) for c in kinds if switch.get(c["key"], c.get("active", True))]
    shared = next((_any(c["words"] + c.get("also", [])) for c in kinds if c["key"] == "shared" and switch.get("shared", c.get("active", True))), None)
    on = {name for name, _pattern in watched}
    bulletin = [c["name"] for c in kinds if c.get("bulletin") and c["name"] in on]
    if own := mine.get("products"):
        watched.insert(0, ("Your own products", _any(own, re.I)))
        bulletin = bulletin and ["Your own products", *bulletin]
    return girs, watched, shared, bulletin


def _any(words, flags=0):
    """A pattern for any of the names. The longest goes first, and "Forti*" stands for every name that starts so."""
    each = [re.escape(w.rstrip("*")) + (r"\w*" if w.endswith("*") else "") for w in sorted(words, key=len, reverse=True)]
    return re.compile(r"(?<!\w)(?:" + "|".join(each) + r")(?!\w)", flags)


class Requirements:
    def __init__(self, folder=CONTENT):
        self.folder = folder
        self.girs, self.watched, self.shared, self.bulletin = load(folder)
        self.keys = {c["key"]: c["name"] for c in read("products.yaml", folder, list) if any(c["name"] == name for name, _ in self.watched)} if (folder / "products.yaml").is_file() else {}

    def product(self, title):
        """The category of the product that a title names, or an empty string."""
        return next((name for name, pattern in self.watched if pattern.search(title)), "")

    def counts(self, title):
        """Does a flaw with this title go into the bulletin? If no category is marked for it, all of them do."""
        kind = self.product(title)
        return not self.watched or bool(kind) and (not self.bulletin or kind in self.bulletin)

    def through_shared(self, title):
        """Does the title speak of an attack through a service that many organisations share?"""
        return bool(self.shared and self.shared.search(title) and ABUSE.search(title))

    @staticmethod
    def flaw(title, section):
        return section == "kev" or bool(FLAW.search(title))

    def assign(self, title, text, section, at_home, iocs=0, ttps=0):
        """The first yes wins, so the requirements never overlap."""
        opening = f"{title}\n{text[:OPENING]}"
        if at_home:
            return ATTACKS
        if self.flaw(title, section) and self.counts(title):
            return FLAWS
        if section != "kev" and (self.through_shared(title) or iocs >= 3 or ttps or SUPPLY.search(opening) or MASS.search(opening) or THREAT.search(title)):
            return ELSEWHERE
        return ""
