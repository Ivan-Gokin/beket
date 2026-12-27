"""Which intelligence requirement an item serves. Fixed rules, no AI. The weekly brief is built around the requirements."""
import re

import yaml

from .sources import CONFIG
from .topics import OPENING

FLAW = re.compile(r"CVE-\d{4}-\d+|vulnerabilit|vulnérabilit|\bflaws?\b|zero-?day|0-?day|\bRCE\b|\bpatch(?:es|ed)?\b|exploit|security (?:update|advisory|bulletin)|authentication bypass|вразлив|експлойт", re.I)
SUPPLY = re.compile(r"supply[- ]chain|malicious (?:npm|pypi|package|extension|update)|\b(?:npm|PyPI) (?:package|worm)|trojani[sz]ed|ланцюг\w* постачан", re.I)
MASS = re.compile(r"infostealer|info-stealer|stealer|ransomware|credential (?:theft|phishing|stuffing)|phishing[- ]kit|phishing-as-a-service|ClickFix|botnet|access broker|стілер|вимагач|фішинг", re.I)
THREAT = re.compile(r"malware|backdoor|campaign|threat actor|\bAPT|espionage|loader|trojan|wiper|\bC2\b|атак", re.I)
PEOPLE = re.compile(r"Signal|WhatsApp|Telegram|месенджер|messenger|Android|\biOS\b|смартфон|smartphone|співбесід|job (?:offer|interview)", re.I)
EXPLOIT = re.compile(r"(?<!no )(?<!without a )(?:proof[- ]of[- ]concept|\bPoC\b|public(?:ly available)? exploit|exploit(?: code)? (?:(?:is|was) (?:now )?public|(?:(?:is|was) )?(?:now )?(?:released|published|available)\b)|публічн\w+ експлойт)", re.I)
ABUSE = re.compile(r"token|OAuth|secrets?\b|credential|account|hijack|breach|abus|stolen|steal|phish|\bMFA\b|compromis|intrusion|attack|hack|malicious|threat", re.I)
ENTRY = {"T1566.001", "T1566.002", "T1566.003", "T1598.003", "T1189", "T1190", "T1195", "T1091", "T1204.004"}
ANSWERS = ("groups", "entry", "fresh", "people", "kev", "epss", "cves", "supply", "mass", "shared", "no", "partly")
CVE = re.compile(r"CVE-\d{4}-\d{4,}")


def load(folder=CONFIG):
    """(requirements, [(category name, pattern)] that count for GIR-2, first match wins, pattern of shared online services). No categories at all means that every flaw counts."""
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
        if not isinstance(c, dict) or not {"key", "name", "words"} <= set(c) or set(c) - {"key", "name", "words", "active"} or not all(isinstance(w, str) and w.strip("* ") for w in c["words"]):
            raise SystemExit(f"products.yaml: a category needs key, name and words, and may have active: {c}")
    if not isinstance(switch, dict) or set(switch) - {c["key"] for c in kinds} or not all(isinstance(v, bool) for v in switch.values()):
        raise SystemExit(f"my_girs.yaml: categories switches {', '.join(c['key'] for c in kinds)} to true or false")
    watched = [(c["name"], _any(c["words"])) for c in kinds if switch.get(c["key"], c.get("active", True))]
    shared = next((_any(c["words"]) for c in kinds if c["key"] == "shared" and switch.get("shared", c.get("active", True))), None)
    if own := mine.get("products"):
        watched.insert(0, ("Your own products", _any(own, re.I)))
    return girs, watched, shared


def _any(words, flags=0):
    """A pattern for any of the names. The longest goes first, and "Forti*" stands for every name that starts so."""
    each = [re.escape(w.rstrip("*")) + (r"\w*" if w.endswith("*") else "") for w in sorted(words, key=len, reverse=True)]
    return re.compile(r"(?<!\w)(?:" + "|".join(each) + r")(?!\w)", flags)


class Requirements:
    def __init__(self, folder=CONFIG):
        self.folder = folder
        self.girs, self.watched, self.shared = load(folder)

    def product(self, title):
        """The category of the product that a title names, or an empty string."""
        return next((name for name, pattern in self.watched if pattern.search(title)), "")

    def through_shared(self, title):
        """Does the title speak of an attack through a service that many organisations share?"""
        return bool(self.shared and self.shared.search(title) and ABUSE.search(title))

    @staticmethod
    def flaw(title, section):
        return section == "kev" or bool(FLAW.search(title))

    def assign(self, title, text, section, on_ukraine, iocs=0, ttps=0):
        """The first yes wins, so the requirements never overlap."""
        opening = f"{title}\n{text[:OPENING]}"
        if on_ukraine:
            return "GIR-1"
        if self.flaw(title, section) and (not self.watched or self.product(title)):
            return "GIR-2"
        if section != "kev" and (self.through_shared(title) or iocs >= 3 or ttps or SUPPLY.search(opening) or MASS.search(opening) or THREAT.search(title)):
            return "GIR-3"
        return ""
