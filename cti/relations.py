"""How clusters are linked. A person keeps the list; the pipeline only points at sentences that may hold a new link."""
import csv
import io
import re

import yaml

from . import language
from .fetch import host_allowed
from .landscape import _cell
from .sources import CONFIG, _read

KINDS = ("passes access to", "works with", "uses tools of", "part of", "overlaps with", "resembles", "also numbered", "none")
SURE = {"high": "2", "": "2", "medium": "3", "low": "4"}      # what the source says about its own claim, as an Admiralty number
RATING = re.compile(r"[A-F][1-6]")
TABLE = "landscape/relations.csv"
CUE = re.compile(r"субкластер|об'єдна|об’єдна|пов'яза|пов’яза|спільн|переда(?:в|л|ч)|асоці|схож|merged|hand(?:ed|s|ing)?[\s-]?(?:off|over)|passed|overlap|collaborat|cooperat|"
                 r"shar(?:ed|es|ing) (?:access|infrastructure|tools?|code)|joint(?:ly)?|same (?:operators?|actors?|group)|subcluster|subgroup|on behalf of|similar(?:ity|ities)? (?:to|with)", re.I)


def _grades(folder):
    """{source id: (its Admiralty letter, its hosts)}, from the same lists that grade the feeds. Social sites are shared by everyone, so their hosts don't count."""
    known = {}
    for name in ("sources.yaml", "my_sources.yaml"):
        for s in _read(folder / name):
            if s.get("id"):
                known[s["id"]] = {**known.get(s["id"], {}), **s}
    return {sid: (s["grade"], [] if s.get("section") == "social" else s.get("hosts") or []) for sid, s in known.items() if s.get("grade")}


def rate(link, grades):
    """B2 = the source is usually reliable, the claim is probably true. A rating you write yourself always wins."""
    plain = lambda name: re.sub(r"[\W_]+", "", name.casefold())
    letter = link.get("grade") or next((g for sid, (g, _) in grades.items() if plain(sid) == plain(link["by"])), None) \
        or next((g for g, hosts in grades.values() if host_allowed(link["url"], hosts)), "F")
    return link.get("rating") or letter + ("1" if link.get("confirmed") else SURE[link["sure"]])


def load(folder=CONFIG):
    raw, grades = [], _grades(folder)
    for name in ("relations.yaml", "my_relations.yaml"):
        path = folder / name
        try:
            rows = (yaml.safe_load(path.read_text("utf-8")) if path.is_file() else None) or []
        except yaml.YAMLError as err:
            raise SystemExit(f"{name} is not valid YAML: {err}") from None
        for r in rows if isinstance(rows, list) else [rows]:
            if name.startswith("my_") and isinstance(r, dict):       # your entry changes a shared link: its rating or comment, "reviewed", or "link: none" to drop it
                shared = next((x for x in raw if (x["from"], x["to"]) == (r.get("from"), r.get("to"))), None)
                if shared:
                    raw.remove(shared)
                    r = {**shared, **r}
            ok = isinstance(r, dict) and r.get("from") and r.get("to") and r.get("link") in KINDS and r.get("sure", "") in SURE \
                and RATING.fullmatch(str(r.get("rating", "A1"))) and str(r.get("grade", "A")) in tuple("ABCDEF") and str(r.get("confirmed", "https://")).startswith("https://")
            if not ok or r["link"] != "none" and not (r.get("by") and re.fullmatch(r"\d{4}(-\d\d){0,2}", str(r.get("date", ""))) and str(r.get("url", "")).startswith("https://")):
                raise SystemExit(f"{name}: a link needs from, to, by, date, an https url, and link as one of {', '.join(KINDS)}. A rating is like B2, a grade a letter from A to F, confirmed a link: {r}")
            raw.append(r)
    full = [{"sure": "", "note": "", "by": "", "url": "", "confirmed": "", **r, "date": str(r.get("date", "")), "reviewed": str(r.get("reviewed", ""))} for r in raw]
    return [{**r, "rating": rate(r, grades)} for r in full]


class Links:
    def __init__(self, rules, folder=CONFIG):
        self.rules, self.all, self.uk = rules, load(folder), language.load("uk", folder)
        self.known = {self._pair(self._group(r["from"]), self._group(r["to"])) for r in self.all}
        self.shown = [r for r in self.all if r["link"] != "none"]

    def _group(self, name):
        return next(iter(self.rules.groups_in(name)), name)

    @staticmethod
    def _pair(a, b):
        return tuple(sorted((a, b)))

    def possible(self, text):
        """[(group, group, sentence)] for links nobody has recorded or rejected yet."""
        out = {}
        for sentence in re.split(r"(?<=[.!?])\s+|\n", text):
            if len(sentence) < 600 and CUE.search(sentence):
                groups = sorted(self.rules.groups_in(sentence))
                for n, a in enumerate(groups):
                    for b in groups[n + 1:]:
                        if len(groups) <= 3 and self._pair(a, b) not in self.known:       # a longer list is usually an overview
                            out.setdefault(self._pair(a, b), " ".join(sentence.split())[:240])
        return [(a, b, s) for (a, b), s in out.items()]

    def candidates(self, rows):
        """{pair: (sentence, report)}, the newest sentence for each pair."""
        out = {}
        for r in rows:
            for a, b, sentence in r.get("possible") or []:
                if self._pair(a, b) not in self.known:
                    out[(a, b)] = (sentence, r)
        return out

    def page(self, rows, escape):
        out = ["", "## How the groups are linked", "", "The rating follows the Admiralty scale. The letter is the source: A reliable, B usually reliable, C fairly reliable, D not usually reliable, E unreliable, F can't be judged. "
               "The number is the claim: 1 confirmed by a second source, 2 probably true, 3 possibly true, 4 doubtful, 5 improbable, 6 can't be judged.", "",
               "| Group | Link | Group | Rating | Source and comment |", "| --- | --- | --- | --- | --- |"]
        for r in sorted(self.shown, key=lambda r: (KINDS.index(r["link"]), r["to"], r["from"])):
            note = (f". {escape(r['note'])}" if r["note"] else "") + (f" ([confirmed here]({r['confirmed']}))" if r["confirmed"] else "")
            out.append(f"| {escape(r['from'])} | {r['link']} | {escape(r['to'])} | {r['rating']} | [{escape(r['by'])}, {r['date']}]({r['url']}){note} |")
        if found := self.candidates(rows):
            out += ["", "### Possible links to check", "", "A report names both groups in one sentence. Add the link to `config/my_relations.yaml`, or reject it there.", ""]
            out += [f"- {escape(a)} and {escape(b)}: \"{escape(s)}\" ([{escape(r['source'])}, {r['date']}]({r['url']}))"
                    for (a, b), (s, r) in sorted(found.items(), key=lambda x: x[1][1]["date"], reverse=True)[:25]]
        return "\n".join(out) + "\n"

    def news(self, rows, last_run):
        return [(f"{a} and {b}: \"{s[:160]}\"", r["url"]) for (a, b), (s, r) in self.candidates(rows).items() if r["run"] and r["run"] > last_run]

    def sheet(self, released=False):
        buf = io.StringIO()
        write = csv.writer(buf, lineterminator="\n")
        write.writerow(["from", "link", "to", "rating", "how_sure", "source", "date", "url", "comment", "comment_uk", "confirmed", "reviewed"])
        write.writerows([_cell(v) for v in (*(r[k] for k in ("from", "link", "to", "rating", "sure", "by", "date", "url", "note")), self.uk(r["note"]), r["confirmed"], r["reviewed"])] for r in self.shown if r["reviewed"] or not released)
        return "\ufeff" + buf.getvalue()
