"""Which intelligence requirement an item serves. Fixed rules, no AI. The weekly brief is built around the requirements."""
import re

import yaml

from .sources import CONFIG
from .topics import OPENING

FLAW = re.compile(r"CVE-\d{4}-\d+|vulnerabilit|zero-?day|0-?day|\bRCE\b|\bpatch(?:es|ed)?\b|exploit|security (?:update|advisory|bulletin)|authentication bypass|вразлив|експлойт", re.I)
SUPPLY = re.compile(r"supply[- ]chain|malicious (?:npm|pypi|package|extension|update)|\b(?:npm|PyPI) (?:package|worm)|trojani[sz]ed|ланцюг\w* постачан", re.I)
MASS = re.compile(r"infostealer|info-stealer|stealer|ransomware|credential (?:theft|phishing|stuffing)|phishing[- ]kit|phishing-as-a-service|ClickFix|botnet|access broker|стілер|вимагач|фішинг", re.I)
THREAT = re.compile(r"malware|backdoor|campaign|threat actor|\bAPT|espionage|loader|trojan|wiper|\bC2\b|атак", re.I)
PEOPLE = re.compile(r"Signal|WhatsApp|Telegram|месенджер|messenger|Android|\biOS\b|смартфон|smartphone|situational awareness|ситуаційн\w+ обізнаност|Kropyva|Кропив|співбесід|job (?:offer|interview)", re.I)
EXPLOIT = re.compile(r"(?<!no )(?<!without a )(?:proof[- ]of[- ]concept|\bPoC\b|public(?:ly available)? exploit|exploit(?: code)? (?:(?:is|was) (?:now )?public|(?:(?:is|was) )?(?:now )?(?:released|published|available)\b)|публічн\w+ експлойт)", re.I)
ENTRY = {"T1566.001", "T1566.002", "T1566.003", "T1598.003", "T1189", "T1190", "T1195", "T1091", "T1204.004"}
ANSWERS = ("groups", "entry", "fresh", "people", "kev", "epss", "cves", "supply", "mass", "no", "partly")
CVE = re.compile(r"CVE-\d{4}-\d{4,}")


def load(folder=CONFIG):
    def read(name):
        path = folder / name
        try:
            return (yaml.safe_load(path.read_text("utf-8")) if path.is_file() else None) or None
        except yaml.YAMLError as err:
            raise SystemExit(f"{name} is not valid YAML: {err}") from None

    girs, mine = read("girs.yaml") or [], read("my_girs.yaml") or {}
    if not isinstance(mine, dict) or set(mine) - {"girs", "products"} or not all(isinstance(p, str) and p.strip() for p in mine.get("products") or []):
        raise SystemExit("my_girs.yaml takes girs and products, and a product is a name")
    byid = {g["id"]: g for g in girs}
    for g in mine.get("girs") or []:
        if not isinstance(g, dict) or g.get("id") not in byid or set(g) - {"id", "name", "question", "decision", "parts"}:
            raise SystemExit(f"my_girs.yaml: an entry needs the id of one of {', '.join(byid)}, and may change name, question, decision and parts: {g}")
        byid[g["id"]].update(g)
    for g in girs:
        for p in g["parts"]:
            if not isinstance(p, dict) or not {"id", "question", "answer"} <= set(p) or p["answer"].partition(": ")[0] not in ANSWERS:
                raise SystemExit(f"{g['id']}: a part needs id, question, and answer as one of {', '.join(ANSWERS)}: {p}")
    return girs, mine.get("products") or []


class Requirements:
    def __init__(self, folder=CONFIG):
        self.folder = folder
        self.girs, products = load(folder)
        self.products = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(p) for p in products) + r")(?!\w)", re.I) if products else None

    def assign(self, title, text, section, on_ukraine, iocs=0, ttps=0):
        """The first yes wins, so the requirements never overlap."""
        opening = f"{title}\n{text[:OPENING]}"
        if on_ukraine:
            return "GIR-1"
        if section == "kev" or FLAW.search(title):
            if not self.products or self.products.search(opening):
                return "GIR-2"
        if section != "kev" and (iocs >= 3 or ttps or SUPPLY.search(opening) or MASS.search(opening) or THREAT.search(title)):
            return "GIR-3"
        return ""
