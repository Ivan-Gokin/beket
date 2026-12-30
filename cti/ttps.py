"""Which techniques each group was seen using, with the report behind every one. Fixed rules, no AI.

landscape/techniques.csv is the history: one row for a group, a technique and a report. Rows are added and never dropped, so it outlives the reports' own data.
If a report is still known, its rows are worked out again, so a better rule corrects them."""
import csv
import io
import re

from .content import CONTENT, read
from .landscape import _cell, _seen

KEY = "landscape/techniques.csv"
COLUMNS = ("group", "technique", "name", "tactic", "seen", "how", "words", "source", "title", "url", "recorded")
QUOTED = re.compile(r'(T\d{4}(?:\.\d{3})?): "([^"]*)"')


class Attack:
    """MITRE ATT&CK: {tactic: name} in the order of the matrix, and every technique. From attack.yaml."""
    def __init__(self, folder=CONTENT):
        data = read("attack.yaml", folder)
        self.version, self.tactics, self.techniques = data["version"], data["tactics"], data["techniques"]
        if bad := {x for t in self.techniques.values() for x in t["tactics"]} - set(self.tactics):
            raise SystemExit(f"attack.yaml: unknown tactics {', '.join(sorted(bad))}")

    def name(self, number):
        """With the parent's name, because "Python" alone says little."""
        own, parent = self.techniques[number]["name"], self.techniques.get(number.split(".")[0], {}).get("name", "")
        return own if "." not in number or not parent else f"{parent}: {own}"

    def tactic(self, number):
        return self.techniques[number]["tactics"][0]


def of_line(line):
    """{technique: the words it rests on, empty if the report names the number itself}, from a line of the national team's table."""
    return {**dict(QUOTED.findall(line.get("ttp_evidence") or "")), **{t: "" for t in (line.get("ttps_stated") or "").split("; ") if t}}


def of_text(title, text, techniques):
    return {**techniques.mapped(f"{title}\n{text}"), **{t: "" for t in techniques.stated(text)}}


def evidence(rows, attack, today=""):
    """Rows of the table. A report on several groups doesn't say who used what, so it counts for none."""
    return [{"group": r["groups"][0], "technique": t, "name": attack.name(t), "tactic": attack.tactic(t), "seen": _seen(r), "how": (r.get("how") or {}).get(t) or ("found by words" if words else "stated in the report"), "words": words,
             "source": r["source"], "title": r["title"], "url": r["url"], "recorded": today}
            for r in rows if len(r["groups"]) == 1 for t, words in (r.get("ttps") or {}).items() if t in attack.techniques]


def saved(store):
    text = (store.get(KEY) or b"").decode().lstrip("\ufeff")
    return [{**r, **{k: r[k][1:] for k in r if r[k] and r[k][0] == "'" and r[k][1:2] in tuple("=+-@")}} for r in csv.DictReader(io.StringIO(text))]


def merged(old, new, read_now):
    """The history with the newest findings. read_now: addresses of the reports whose techniques were worked out this time."""
    key = lambda r: (r["group"], r["technique"], r["url"])
    first = {key(r): r["recorded"] for r in old}
    rows = {key(r): r for r in old if r["url"] not in read_now}
    rows.update({key(r): {**r, "recorded": first.get(key(r)) or r["recorded"]} for r in new})
    return sorted(rows.values(), key=lambda r: (r["group"].casefold(), r["technique"], r["seen"], r["url"]))


def update(store, rows, attack, today):
    out = merged(saved(store), evidence(rows, attack, today), {r["url"] for r in rows if r.get("ttps")})
    store.put(KEY, sheet(out).encode())
    return out


def sheet(rows):
    buf = io.StringIO()
    write = csv.DictWriter(buf, COLUMNS, lineterminator="\n")
    write.writeheader()
    write.writerows({k: _cell(r[k]) for k in COLUMNS} for r in rows)
    return "\ufeff" + buf.getvalue()
