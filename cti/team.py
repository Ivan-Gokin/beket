"""The national team's reports in one table: number, attribution, tools, techniques and text. Fixed rules, no AI.

Only the text is stored. Everything else is worked out again for each export, so a better rule improves old rows too.
In a public repository it is the other way round: the facts are stored and the text is not.
The archive is read bit by bit, a few reports per run, until it is complete.
"""
import csv
import io
import json
import re
from datetime import datetime, timedelta

import yaml
from bs4 import BeautifulSoup

from . import parse
from .content import CONTENT, PLACE, WORDS
from .fetch import FetchError, fetch
from .girs import CVE, PEOPLE
from .knowledge import sectors_in
from .landscape import INDICATORS, _cell
from .sourced import victims_in
from .ttps import of_line

KEY, TABLE = f"{PLACE.folder}/reports.jsonl", f"{PLACE.folder}/reports.csv"
BIGGEST = 60_000_000            # screenshots are embedded in the page
PER_RUN, PAGES_PER_RUN, PAUSE = 15, 10, 2
RECENT = timedelta(days=14)
FACTS = 8                       # goes up when facts() stores something new
CELL = 32_000                   # a spreadsheet cell holds 32,767 characters

STATED = re.compile(r"\bT1\d{3}(?:\.\d{3})?\b")
ADVICE, ATTRIBUTION = WORDS("advice"), WORDS("attribution")


# ---------- techniques ----------

class Techniques:
    def __init__(self, folder=CONTENT):
        data = yaml.safe_load((folder / "ttps.yaml").read_text("utf-8"))
        self.version, self.retired = data["version"], data["retired"]
        self.names = {t["id"]: t["name"] for t in data["techniques"]}
        self.hunt = {t["id"]: t["hunt"] for t in data["techniques"] if t.get("hunt")}
        self.rules = [(t["id"], re.compile(t["words"], re.I) if t.get("words") else None, re.compile(t["raw"], re.I) if t.get("raw") else None)
                      for t in data["techniques"]]

    def current(self, number):
        for _ in range(3):
            number = self.retired.get(number, number)
        return number

    def stated(self, text):
        return sorted({self.current(n) for n in STATED.findall(text)})

    def mapped(self, text):
        """{technique: the words it rests on}. Advice on protection is left out, because it names tools nobody used."""
        prose = INDICATORS.split(text)[0]
        # Dots inside names and dates would end a sentence too early.
        plain = re.sub(r"\.(?=\S)", "·", prose)
        sentences = [s for s in re.split(r"(?<=[.!?;])\s+|\n", plain) if not ADVICE.search(s)]
        out = {}
        for number, words, raw in self.rules:
            hit = next((m for s in sentences if (m := words.search(s))), None) if words else None
            hit = hit or (raw.search("\n".join(l for l in text.splitlines() if not ADVICE.search(l))) if raw else None)
            if hit:
                words_ = " ".join(hit[0].replace("·", ".").replace('"', "'").split())
                out[number] = words_ if len(words_) <= 120 else f"{words_[:55]} ... {words_[-60:]}"
        return out


# ---------- storage ----------

def saved(store):
    return [json.loads(line) for line in (store.get(KEY) or b"").decode().splitlines() if line]


def add(store, new, digest=None):
    """digest turns a row into its facts; a public store never gets a row without it."""
    if new:
        if store.public and not digest:
            raise ValueError("a public store takes no report texts")
        new, rows = [digest(r) if digest else r for r in new], {r["id"]: r for r in saved(store)}
        for r in new:       # keep the run that first brought it, so a replay changes nothing
            rows[r["id"]] = {**r, "run": rows.get(r["id"], r)["run"]}
        ordered = sorted(rows.values(), key=lambda r: (r["date"], r["id"]))
        store.put(KEY, "\n".join(json.dumps(r, ensure_ascii=False) for r in ordered).encode())


def row(number, title, text, when, run=""):
    return {"id": str(number), "date": when.date().isoformat() if when else "", "title": " ".join(title.split()),
            "url": PLACE.page.format(number), "text": text, "run": run}


def facts(r, land, techniques, links):
    """What the rest of the program needs to know about a report. From its text, or as it was stored."""
    if "text" not in r:
        return _regroup(r["facts"], land)
    whole = f"{r['title']}\n{r['text']}"
    line, seen = describe(r, land, techniques), land.read(r["title"], r["text"], True)
    return {"line": {k: v for k, v in line.items() if k != "report_text"}, "read": seen, "techniques": {n: techniques.names[n] for n in techniques.mapped(whole)},
            "people": bool(PEOPLE.search(r["text"])), "cves": list(dict.fromkeys(CVE.findall(r["text"]))), "possible": links.possible(INDICATORS.split(r["text"])[0]),
            "sectors": sectors_in(r["title"], r["text"]), "victims": victims_in(r["title"], INDICATORS.split(r["text"])[0])}


def _regroup(known, land):
    """A stored report that names one number and one group: if a person has moved that number to another group since, the report goes with it."""
    line, seen = known["line"], known["read"]
    number = line.get("clusters", "")
    if not seen or len(seen[0]) != 1 or not PLACE.number.fullmatch(number):
        return known
    now, before = (next(iter(land.rules.groups_in(name)), name) for name in (number, seen[0][0]))
    if now == before or land.left_out(now):
        return known
    return {**known, "line": {**line, "group": now, "country": land.rules.countries.get(now) or ""}, "read": [[now], seen[1]]}


def digest(r, land, techniques, links):
    """The row without its text."""
    return {**{k: v for k, v in r.items() if k != "text"}, **({"read": FACTS} if "text" in r else {}), "facts": facts(r, land, techniques, links)}


def strip(store, land, techniques, links):
    """Replace every stored text with its facts. Returns how many there were."""
    rows = saved(store)
    full = [r for r in rows if "text" in r]
    if full:
        store.put(KEY, "\n".join(json.dumps(digest(r, land, techniques, links), ensure_ascii=False) for r in rows).encode())
    return len(full)


# ---------- the archive ----------

def _listed(body):
    """[(id, title, date)] and the total, from one page of the archive list."""
    raw = body.decode("utf-8", "replace").lstrip("\ufeff \r\n")
    if raw.startswith("{"):
        d = json.loads(raw)
        rows, total = [(i["id"], i["title"], i["date"]) for i in d["items"]], d["count"]
    else:
        soup = BeautifulSoup(raw, "xml")
        found = [i for i in soup.find_all("items") if i.find("title", recursive=False)]
        rows = [tuple(i.find(k, recursive=False).get_text() for k in ("id", "title", "date")) for i in found]
        total = soup.find("count").get_text()
    return [(str(int(n)), t, datetime.strptime(d[:10], "%d.%m.%Y")) for n, t, d in rows], int(total)


def read_archive(store, state, client, sleep, run_id, now, digest=None):
    """Fetch new reports and a few old ones. A problem only postpones the rest to the next run."""
    at = state.setdefault(PLACE.folder, {"page": 0, "done": False, "missed": []})
    if at.get("facts") != FACTS:        # the program wants to know more than it once stored: read the archive again, bit by bit
        at.update(page=0, done=False, facts=FACTS)
    have, new = {r["id"] for r in saved(store) if "text" in r or r.get("read") == FACTS}, []
    try:
        for turn in range(1 if at["done"] else PAGES_PER_RUN):
            page = at["page"] if turn else 0        # always look at the newest first
            sleep(PAUSE)
            try:
                listed, total = _listed(fetch(client, PLACE.list.format(page), {"Accept": "application/json"}, hosts=PLACE.hosts, sleep=sleep).body)
            except (ValueError, KeyError, AttributeError, TypeError):
                raise FetchError("the archive list has changed its format") from None
            at["total"] = total
            for number, title, when in listed:
                if number in have or number in at["missed"]:
                    continue
                if len(new) == PER_RUN:
                    raise StopIteration
                sleep(PAUSE)
                try:
                    body = fetch(client, PLACE.article.format(number), {"Accept": "application/json"}, hosts=PLACE.hosts, sleep=sleep, most=BIGGEST).body
                    fresh = now.replace(tzinfo=None) - when < RECENT
                    new.append(row(number, title, parse.team_text(body), when, run_id if fresh else ""))
                    have.add(number)
                except (FetchError, ValueError, KeyError):
                    at["missed"].append(number)
            if not turn:
                continue
            if not listed:
                at["done"] = True
                break
            at["page"] += 1
        at.pop("error", None)
    except StopIteration:
        at.pop("error", None)
    except FetchError as err:
        at["error"] = str(err)
    add(store, new, digest)
    at["have"] = len(have)
    return len(new)


# ---------- the table ----------

def describe(r, land, techniques):
    """Everything the table says about one report."""
    if "text" not in r:
        return {**{PLACE.old_columns.get(k, k): v for k, v in _regroup(r["facts"], land)["line"].items()}, "report_text": ""}
    rules, prose = land.rules, INDICATORS.split(r["text"])[0]
    numbers = list(dict.fromkeys(PLACE.numbers.findall(r["title"]))) or list(dict.fromkeys(PLACE.numbers.findall(prose[:1500])))
    seen = land.read(r["title"], r["text"], True) or ([], [])
    said = next((s for s in re.split(r"(?<=[.!?])\s+|\n", prose) if ATTRIBUTION.search(s) and PLACE.numbers.search(s)), "")
    mapped, stated = techniques.mapped(f"{r['title']}\n{r['text']}"), techniques.stated(r["text"])
    return {"report_id": "; ".join(PLACE.report_name.format(n) for n in dict.fromkeys(PLACE.report.findall(r["title"]))), "article": r["id"], "date": r["date"], "title": r["title"],
            "clusters": "; ".join(numbers), "group": "; ".join(seen[0]),
            "country": "; ".join(sorted({c for g in seen[0] if (c := rules.countries.get(g))})), "attribution_text": " ".join(said.split())[:500],
            "tools": "; ".join(seen[1]), "ttps_stated": "; ".join(stated),
            "ttps_mapped": "; ".join(f"{n} {techniques.names[n]}" for n in mapped),
            "ttp_evidence": "; ".join(f"{n}: \"{words}\"" for n, words in mapped.items()),
            "url": r["url"], "report_text": prose.strip()}


COLUMNS = ("report_id", "article", "date", "title", "clusters", "group", "country", "attribution_text", "tools", "ttps_stated", "ttps_mapped", "ttp_evidence", "url", "report_text")


def sheet(rows, land, techniques):
    buf = io.StringIO()
    write = csv.DictWriter(buf, COLUMNS, lineterminator="\n")
    write.writeheader()
    for r in reversed(rows):
        line = describe(r, land, techniques)
        if len(line["report_text"]) > CELL:
            line["report_text"] = line["report_text"][:CELL] + " [cut, the rest is at the url]"
        write.writerow({k: _cell(v) for k, v in line.items()})
    return "\ufeff" + buf.getvalue()


def for_landscape(rows, land, links, techniques):
    """The same reports as entries of the landscape."""
    out = []
    for r in rows:
        known = facts(r, land, techniques, links)
        if seen := known["read"]:
            out.append({"id": parse.item_id(r["url"]), "date": r["date"], "source": PLACE.team, "url": r["url"], "title": r["title"],
                        "groups": seen[0], "tools": seen[1], "run": r["run"],
                        "possible": known["possible"], "sectors": known.get("sectors") or [], "ttps": of_line(known["line"]), "victims": known.get("victims") or {}})
    return out
