"""Who attacks the country and with what, kept from the reports the pipeline collects. Fixed rules, no AI.

Every line rests on a report. content/landscape.yaml holds the starting list and the judgement whether a group picks its
victims or attacks anyone; content/my_landscape.yaml adds to it or overrules it. New reports are added by themselves.
"""
import csv
import io
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta

import yaml

from . import clusters, language, readings, sourced
from .content import CONTENT, PLACE, WORDS
from .knowledge import load_tools
from .parse import item_id
from .topics import OPENING, REPEATED

KEY, PAGE, TABLE, LIST = "landscape/reports.json", "landscape/landscape.md", "landscape/groups.csv", "landscape/landscape.json"
AIMS = {"targeted": "Picks its victims", "mass": "Attacks anyone", "both": "Both", "unclear": "Not judged yet"}
NEAR, FAR, OVERVIEW = 45, 180, 3         # days between attacks of one campaign, the same with a shared tool, and groups in an overview
ACTIVE, QUIET, WEEK = timedelta(days=183), timedelta(days=548), timedelta(days=7)

NOISE, AT_HOME, INDICATORS = WORDS("not_an_attack"), WORDS("attack_here"), WORDS("indicators")
QUOTED = re.compile(r"\"[^\"\n]{0,200}\"|«[^»\n]{0,200}»|“[^”\n]{0,200}”|%[A-Z]+%\S*|\S*[\\/]\S*")
CAPITALS = re.compile(r"(?<![\w.#%$-])[A-Z][A-Z0-9]+(?:[.\-][A-Z0-9]+)*(?![\w#])")
SUFFIX, CUE, NOT_TOOLS = WORDS("tool_name", 0), WORDS("tool_nearby"), set(WORDS.plain("not_tools"))


def load_config(folder=CONTENT):
    """(starting reports, judgements, tool names, groups to leave out, the national team's own ranking, threats not seen here yet, types of organisation)"""
    reports, groups, tools, hide, ranking, elsewhere, sectors = [], {}, {}, set(), [], {}, {}
    families = clusters.load(folder)[0] or {"none": "Nobody named"}
    for name in ("landscape.yaml", "my_landscape.yaml"):
        path = folder / name
        try:
            data = (yaml.safe_load(path.read_text("utf-8")) if path.is_file() else None) or {}
        except yaml.YAMLError as err:
            raise SystemExit(f"{name} is not valid YAML: {err}") from None
        if not isinstance(data, dict) or set(data) - {"reports", "groups", "tools", "hide", "ranking", "elsewhere", "sectors"}:
            raise SystemExit(f"{name} takes reports, groups, tools, hide, ranking, elsewhere and sectors")
        sectors.update(data.get("sectors") or {})
        for r in data.get("reports") or []:
            if not isinstance(r, dict) or not {"date", "source", "url", "groups"} <= set(r) or not isinstance(r["date"], date) or not isinstance(r.get("until", r["date"]), date) or not str(r["url"]).startswith("https://"):
                raise SystemExit(f"{name}: a report needs a date, source, https url and groups; until is a date too: {r}")
            reports.append({"id": item_id(r["url"]), "date": r["date"].isoformat(), "source": r["source"], "url": r["url"], "title": r.get("title", ""), "ttps": {t: "" for t in r.get("ttps") or []}, "victims": {k: "" for k in r.get("hits") or []},
                            "groups": r["groups"] or [], "tools": r.get("tools") or [], "run": "", "until": r.get("until", r["date"]).isoformat(), "new": r.get("new", "")})
        for g in data.get("groups") or []:
            if not isinstance(g, dict) or not g.get("name") or g.get("aim", "unclear") not in AIMS:
                raise SystemExit(f"{name}: a group needs a name, and its aim must be one of {', '.join(AIMS)}: {g}")
            if g.get("url") and not str(g["url"]).startswith("https://"):
                raise SystemExit(f"{name}: the address of who says so must start with https://: {g}")
            if unknown := {*(g.get("hits") or []), *(g.get("not_hits") or [])} - set(sectors):
                raise SystemExit(f"{name}: {g['name']} goes after {', '.join(sorted(map(str, unknown)))}, which is not under sectors")
            if g.get("family", "none") not in families:
                raise SystemExit(f"{name}: the family of {g['name']} must be one of {', '.join(families)}")
            groups[g["name"].casefold()] = {**groups.get(g["name"].casefold(), {}), **g}
        for t in data.get("tools") or []:
            if isinstance(t, str):
                t = {"name": t}
            if not isinstance(t, dict) or not t.get("name"):
                raise SystemExit(f"{name}: a tool is a name, or a name with \"also\": {t}")
            for n in (t["name"], *(t.get("also") or [])):
                tools[_fold(n)] = t["name"]
        hide |= {str(h).casefold() for h in data.get("hide") or []}
        ranking += data.get("ranking") or []
        for e in data.get("elsewhere") or []:
            e = {**elsewhere.get(str(e.get("name", "")).casefold(), {}), **e} if isinstance(e, dict) else e
            if not isinstance(e, dict) or not {"name", "what", "source", "date", "url"} <= set(e) or not isinstance(e["date"], date) or not str(e["url"]).startswith("https://"):
                raise SystemExit(f"{name}: a threat from elsewhere needs a name, what, source, date and https url: {e}")
            elsewhere[e["name"].casefold()] = e
    ids = Counter()
    for r in reports:            # one report may have an entry for each group
        ids[r["id"]] += 1
        if (n := ids[r["id"]]) > 1:
            r["id"] += f"-{n}"
        for t in r["tools"]:
            tools.setdefault(_fold(t), t)
    return reports, groups, tools, hide, ranking, list(elsewhere.values()), sectors


def _fold(name):
    return re.sub(r"[^\w]|_", "", name).casefold()


class Landscape:
    def __init__(self, rules, folder=CONTENT):
        from . import relations         # it needs this module first
        self.rules, self._grades = rules, relations.source_grades(folder)
        self._rate = relations.rate
        self.start, self.judged, self.tools, self.hide, self.ranking, self.elsewhere, self.sectors = load_config(folder)
        self.read_in_full = readings.load(self.sectors, folder)
        self.activity = readings.activity(folder)
        self.uk = language.load("uk", folder)
        self.clusters = clusters.Clusters(rules, folder)
        self.common = set()         # names that are ordinary words, so they are never looked for in a text
        for t in load_tools(folder)[1]:
            for n in (t["name"], *t["also"]):
                self.tools.setdefault(_fold(n), t["name"])
            if t.get("common"):
                self.common |= {t["name"], *t["also"]}
        for tool in self.clusters.names:
            self.tools.setdefault(_fold(tool), tool)
        names = sorted(({n for n in self.tools.values()} | {t for r in self.start for t in r["tools"]}) - self.common, key=len, reverse=True)
        self.known = re.compile(r"(?<![\w.])(?:" + "|".join(f"{re.escape(n)}|{re.escape(n.upper())}" for n in names) + r")(?!\w)") if names else None

    # ---------- reading a report ----------

    def read(self, title, text, official):
        """(groups, tools) if the report describes an attack on the country, otherwise None. official: written by the national team."""
        if not official and not self.at_home(title, text):
            return None
        in_title = [g for g in self.rules.groups_in(title)]
        groups = [g for g in (in_title or self.rules.about(title, text)[0]) if not self.left_out(g)]
        if not groups and (in_title or not official):
            tools = self.tools_in(title, text, official)
            return ([], tools) if tools and not in_title else None
        tools = self.tools_in(title, text, official)
        return (sorted(groups), tools) if groups or tools else None

    def at_home(self, title, text):
        """Does the report describe an attack on the country, not only mention the country?"""
        hits = [m.start() for m in AT_HOME.finditer(NOISE.sub(" ", f"{title}\n{text}"))]
        return bool(hits) and (hits[0] <= OPENING or len(hits) >= REPEATED)

    def left_out(self, group):
        return group.casefold() in self.hide or self.rules.countries.get(group) == PLACE.code

    def tools_in(self, title, text, official):
        text, *indicators = INDICATORS.split(f"{title}\n{text}")
        found = {m[0]: 1 for m in self.known.finditer(text)} if self.known else {}
        clean = QUOTED.sub(" ", text)
        for m in SUFFIX.finditer(clean):
            if m[0].upper() not in NOT_TOOLS:
                found[m[0]] = 1
        if official:        # the national team names the malware in brackets after a file
            found.update({n: 1 for part in indicators for n in re.findall(r"\(([A-Z][A-Z0-9-]{3,})\)", part) if n not in NOT_TOOLS})
        for m in CAPITALS.finditer(clean):        # the national team writes every tool in capitals; others need a word such as "backdoor" nearby
            word = m[0]
            if (sum(c.isalpha() for c in word) < (4 if official else 6) or sum(c.isdigit() for c in word) > 2 or word in NOT_TOOLS
                    or PLACE.number.match(word) or word.startswith(("CVE-", "CERT-")) or self.rules.groups_in(word)):
                continue
            if official or CUE.search(clean[max(0, m.start() - 60):m.end() + 40]):
                found[word] = 1
        out = {}
        for word in found:
            out.setdefault(_fold(self.name_of(word)), self.name_of(word))
        return sorted(out.values(), key=str.casefold)

    def name_of(self, tool):
        return self.tools.get(_fold(tool), tool)

    # ---------- the list ----------

    def rows(self, store, team=()):
        """All reports, oldest first: the starting list, what the pipeline added, and the national team's own table."""
        merged = {r["id"]: r for r in self.start}
        for r in [*saved(store), *team]:
            known = merged.get(r["id"])
            merged[r["id"]] = {**known, "tools": [*known["tools"], *r["tools"]], "ttps": {**(known.get("ttps") or {}), **(r.get("ttps") or {})}, "sectors": r.get("sectors") or [], "victims": {**(r.get("victims") or {}), **(known.get("victims") or {})}} if known else r
        out = []
        for r in sourced.add_to(merged.values(), store) if store else merged.values():
            r = readings.apply(r, self.read_in_full)
            groups = {name for g in r["groups"] for name in (self.rules.groups_in(g) or {g: 0})}
            groups = [g for g in groups if not self.left_out(g)]
            if groups or not r["groups"]:
                out.append({**r, "groups": sorted(groups), "tools": sorted({_fold(self.name_of(t)): self.name_of(t) for t in r["tools"] if t.upper() not in NOT_TOOLS and not t.startswith("CVE-")}.values(), key=str.casefold)})
        return sorted(out, key=lambda r: (r["date"], r["id"]))

    def table(self, rows, now):
        """One entry per group, most recently reported first."""
        numbers = {}
        for key, groups in self.rules.names.items():
            if PLACE.number.fullmatch(key.upper()) and len(groups) == 1:
                numbers.setdefault(next(iter(groups)), []).append(key.upper())
        ranked = {name for r in self.ranking[-1:] for g in r["most_active"] for name in (self.rules.groups_in(g) or {g: 0})}
        out = []
        for group in {g for r in rows for g in r["groups"]}:
            mine = [r for r in rows if group in r["groups"]]
            tools, fresh = {}, []
            for r in mine:
                unseen = [t for t in r["tools"] if t not in tools] if tools and len(r["groups"]) == 1 else []
                if new := r.get("new") or (r["run"] and unseen and "New tools: " + ", ".join(unseen)):       # written by a person, or a tool this group never used before
                    fresh.append({"date": _seen(r), "what": new, "url": r["url"], "source": r["source"]})
                for t in r["tools"]:
                    if len(r["groups"]) == 1:       # a report on several groups doesn't say who used what
                        tools[t] = r["date"]
            seen = max(map(_seen, mine))
            said = {}               # a field: the newest report that names it as a target. "any" is no field, it only says that the group doesn't choose
            for r in mine:
                for k, words in ((r.get("victims") or {}) if len(r["groups"]) == 1 else (r.get("victims_by") or {}).get(group, {})).items():
                    said[k] = {"url": r["url"], "source": r["source"], "date": r["date"], "words": words}
            age = now.date() - date.fromisoformat(seen)
            judged = self.judged.get(group.casefold(), {})
            cited = judged if judged.get("url") else {}        # who is behind a group is shown only with a public source
            out.append({"group": group, "numbers": sorted(set(numbers.get(group, [])) - {group}), "country": self.rules.countries.get(group) or "",
                        "family": judged.get("family") or self.clusters.family.get(group, "none"),
                        "service": cited.get("service", ""), "sure": cited.get("sure", ""), "words": cited.get("words", ""), "by": cited.get("by", ""), "url": cited.get("url", ""), "rating": self._rating(cited), "confirmed": cited.get("confirmed", ""),
                        "aim": judged.get("aim", "unclear"), "probably": bool(judged.get("probably")), "goal": judged.get("goal", ""), "note": judged.get("note", ""), "warn": judged.get("warn", ""), "reviewed": str(judged.get("reviewed", "")),
                        "status": "active" if age <= ACTIVE else "quiet" if age <= QUIET else "dormant", "most_active": group in ranked,
                        "path": judged.get("path", ""), "ways": judged.get("ways") or [], "hits": [k for k in self.sectors if k in said and k not in (judged.get("not_hits") or []) or k == "any" and k in (judged.get("hits") or [])], "victims": said, "seen": seen, "fresh": fresh[::-1],
                        "week": age <= WEEK, "new_ttp": any(now.date() - date.fromisoformat(f["date"]) <= WEEK for f in fresh),
                        "first": mine[0]["date"], "last": mine[-1]["date"], "last_url": mine[-1]["url"],
                        "year": sum(now.date() - date.fromisoformat(r["date"]) <= timedelta(days=365) for r in mine),
                        "tools": sorted(tools, key=lambda t: (tools[t], t), reverse=True)})
        return sorted(out, key=lambda g: (g["last"], g["most_active"], g["group"]), reverse=True)

    def _rating(self, who):
        """The Admiralty mark of who is behind a group, such as B2, by the same rules as for the links."""
        return self._rate({**who, "sure": who.get("sure", "")}, self._grades) if who.get("service") else ""

    def for_sector(self, table, sector):
        """(groups that go after this type of organisation, groups that no report ties to it). Those that name it come first."""
        named = [g for g in table if sector in g["hits"]]
        anyone = [g for g in table if "any" in g["hits"] and sector not in g["hits"]]
        return named + anyone, [g for g in table if g not in named and g not in anyone]

    def compact(self, rows, now, released=False, older=None, elsewhere=None):
        """The whole list as one small file, for the site and for anyone who reuses it. A report is [date, address, source]; new is [date, what, address]."""
        groups = []
        for g in self.table(rows, now):
            if released and not g["reviewed"]:
                continue
            path = {"path": g["path"], "path_uk": self.uk(g["path"])} if g["path"] else {}
            entry = {"name": g["group"], "numbers": g["numbers"], "family": g["family"], "who": g["service"], "sure": g["words"] or g["sure"], "by": g["by"], "url": g["url"], "aim": g["aim"], "probably": g["probably"], "goal": g["goal"],
                     "hits": g["hits"], **path, "top": g["most_active"], "seen": g["seen"], "new": [[f["date"], f["what"], f["url"]] for f in g["fresh"]], "tools": g["tools"],
                     "reports": [[r["date"], r["url"], r["source"]] for r in reversed(rows) if g["group"] in r["groups"]], "reviewed": g["reviewed"]}
            groups.append({k: v for k, v in entry.items() if v})
        out = {"made": now.date().isoformat(), "sectors": {k: [v, self.uk(v)] for k, v in self.sectors.items()}, "families": {k: [v, self.uk(v)] for k, v in self.clusters.families.items()}, "groups": groups,
               "older": [[c["numbers"], c["name"], c["uk"], c["family"], c["sure"], c["seen"], c["url"]] for c in (self.older(rows, now, released) if older is None else older)],
               "not_here_yet": [[e["name"], e["what"], e["date"].isoformat(), e["url"]] for e in (self.not_here_yet(rows) if elsewhere is None else elsewhere)]}
        return json.dumps(out, ensure_ascii=False, separators=(",", ":"))

    def older(self, rows, now, released=False):
        """Known clusters that no report in this list covers."""
        return [c for c in self.clusters.without_reports(self.table(rows, now)) if c["reviewed"] or not released]

    def campaigns(self, rows):
        """[{group, start, seen, reports, tools}], the latest first. Reports on one group belong together if the attacks were close in time, or share a tool within half a year.
        An overview of many groups adds to a campaign but never starts one."""
        spread, out = Counter(), []
        for url, groups in {(r["url"], g) for r in rows for g in r["groups"]}:
            spread[url] += 1
        for group in sorted({g for r in rows if len(r["groups"]) == 1 for g in r["groups"]}):
            mine, found = sorted((r for r in rows if r["groups"] == [group]), key=_seen), []
            for r in (r for r in mine if spread[r["url"]] < OVERVIEW):
                gap = _days(found[-1]["seen"], _seen(r)) if found else None
                if found and (gap <= NEAR or gap <= FAR and set(r["tools"]) & found[-1]["tools"]):
                    found[-1]["seen"], found[-1]["tools"] = _seen(r), found[-1]["tools"] | set(r["tools"])
                    found[-1]["reports"].append(r)
                else:
                    found.append({"group": group, "start": _seen(r), "seen": _seen(r), "tools": set(r["tools"]), "reports": [r]})
            for r in (r for r in mine if spread[r["url"]] >= OVERVIEW):
                if near := next((c for c in found if _days(c["seen"], _seen(r)) <= NEAR and _days(_seen(r), c["start"]) <= NEAR), None):
                    near["reports"].append(r)
                    near["seen"], near["start"] = max(near["seen"], _seen(r)), min(near["start"], _seen(r))
            out += [{**c, "tools": sorted(c["tools"], key=str.casefold), "reports": sorted(c["reports"], key=lambda r: r["date"], reverse=True)} for c in found]
        return sorted(out, key=lambda c: (c["seen"], c["group"]), reverse=True)

    def news(self, rows, last_run):
        """Groups and tools that first appeared after the last brief. The group is empty if nobody was named."""
        before, out = {}, []
        for r in rows:
            for g in r["groups"] or [""]:
                fresh = [t for t in r["tools"] if t not in before.get(g, set())]
                new = bool(g) and g not in before
                if r["run"] > last_run and r["run"] and (new or fresh):
                    out.append({"group": g, "new": new, "tools": fresh, "url": r["url"], "judged": g.casefold() in self.judged})
                before.setdefault(g, set()).update(r["tools"])
        return out

    def not_here_yet(self, rows):
        """Threats from elsewhere, newest first, without those a report has since tied to the country."""
        seen = {n.casefold() for r in rows for n in (*r["groups"], *r["tools"])} | set(self.hide)
        return sorted((e for e in self.elsewhere if e["name"].casefold() not in seen), key=lambda e: e["date"], reverse=True)

    def page(self, rows, now, escape, known=()):
        table = self.table(rows, now)
        out = [f"# Who attacks {PLACE.country}, {now:%d %B %Y}", "",
               f"{len(table)} groups from {len({r['url'] for r in rows})} public reports since {rows[0]['date'] if rows else 'today'}. Drafted by fixed rules; check a line against its report before you rely on it.", "",
               "A report shows that a group was active, not how active. Groups that nobody has written about lately can still be attacking."]
        out += ["", "## Active in the last 7 days", ""]
        out += [f"- **{escape(g['group'])}**{', new way of attacking' if g['new_ttp'] else ''}: {escape(g['path'])} (seen until {g['seen']}, [report]({g['last_url']}))" for g in table if g["week"]] or ["No report describes an attack from these days. That doesn't mean there were none."]
        for r in self.ranking[-1:]:
            out += ["", f"**Most active, {escape(r['period'])}, on {PLACE.team} data:** {escape(', '.join(r['most_active']))} ([{escape(r['source'])}]({r['url']})). They are marked ★ below."]
        older = self.older(rows, now)
        out += ["", "## By who is behind them", "", f"Groups in bold have a report in this list. The others are older clusters of {PLACE.team}, with the last attack anyone described.", "", "| Behind it | Groups |", "| --- | --- |"]
        for key, name in self.clusters.families.items():
            here = [f"**{escape(g['group'])}**" for g in table if g["family"] == key]
            here += [f"[{', '.join(c['numbers'])}]({c['url']}) {escape(c['name'])}" + (f", {c['seen']}" if c["seen"] else "") for c in older if c["family"] == key]
            if here:
                out.append(f"| {escape(name)} | {'; '.join(here)} |")
        if hints := self.clusters.hints(rows, known):
            out += ["", "### Tools that point to another cluster", "", "Each tool is known from one cluster only. That is a hint, not proof: tools get copied, sold and stolen. Record or reject the pair in `content/my_relations.yaml`.", ""]
            out += [f"- {escape(a or 'A report without a group')} and {escape(b)}: {escape(', '.join(tools))} ([{escape(r['source'])}, {r['date']}]({r['url']}))" for a, b, tools, r in hints]
        for aim, heading in (("targeted", "Picks its victims"), ("both", "Targeted and mass"), ("mass", f"Attacks anyone in {PLACE.country}"), ("unclear", "Not judged yet")):
            part = [g for g in table if g["aim"] == aim]
            if not part:
                continue
            out += ["", f"## {heading}", "", "| Group | How it gets in | Goes after | Wants | Last report | Reports in 12 months | Tools, newest first |", "| --- | --- | --- | --- | --- | --- | --- |"]
            for g in part:
                name = ("★ " if g["most_active"] else "") + f"**{escape(g['group'])}**" + (f" ({', '.join(g['numbers'])})" if g["numbers"] else "")
                origin = ", " + (f"[{escape(g['service'])}]({g['url']})" if g["url"] else escape(g["service"])) + (f" ({escape(g['words'] or g['sure'])})" if g["sure"] else "") if g["service"] else f", {g['country']}" if g["country"] else ""
                tools = escape(", ".join(g["tools"][:10])) + (f" +{len(g['tools']) - 10}" if len(g["tools"]) > 10 else "")
                name += ", probably" if g["probably"] else ""
                out.append(f"| {name}{origin} | {escape(g['path'])} | {escape(', '.join(self.sectors[h] for h in g['hits']))} | {escape(g['goal'])} | [{g['last']}]({g['last_url']}), {g['status']} | {g['year']} | {tools} |")
        if others := self.not_here_yet(rows):
            out += ["", f"## Not reported in {PLACE.country} yet, but could work here", "", f"Our list has no {PLACE.adjective} report on these. That doesn't mean they never happened here.", ""]
            out += [f"- **{escape(e['name'])}:** {escape(e['what'])} ([{escape(e['source'])}, {e['date']}]({e['url']}))" for e in others]
        used = {}
        for r in rows:
            for t in r["tools"]:
                used.setdefault(t, [set(), ""])
                used[t][0].update(r["groups"] if len(r["groups"]) == 1 else [])
                used[t][1] = r["date"]
        shared = sorted(((t, g, d) for t, (g, d) in used.items() if len(g) > 1), key=lambda x: (-len(x[1]), x[0].casefold()))
        if shared:
            out += ["", "## Tools used by more than one group", "", "| Tool | Groups | Last report |", "| --- | --- | --- |"]
            out += [f"| {escape(t)} | {escape(', '.join(sorted(g)))} | {d} |" for t, g, d in shared]
        nobody = [r for r in rows if not r["groups"]]
        if nobody:
            out += ["", "## Not attributed to a group", ""]
            out += [f"- {r['date']}: {escape(', '.join(r['tools']))} ([{escape(r['title'][:90] or r['source'])}]({r['url']}))" for r in reversed(nobody[-20:])]
        return "\n".join(out) + "\n"

    def sheet(self, rows, now, released=False):
        buf = io.StringIO()
        write = csv.writer(buf, lineterminator="\n")
        write.writerow(["group", "numbers", "family", "country", "attributed_to", "how_sure", "attributed_by", "attribution_url", "aim", "goal", "status", "active_this_week", "new_ttp", "path", "path_uk", "goes_after", "most_active", "seen_until", "first_report", "last_report", "reports_12_months", "tools", "last_url", "note", "reviewed"])
        for g in self.table(rows, now):
            if released and not g["reviewed"]:
                continue
            write.writerow([_cell(v) for v in (g["group"], "; ".join(g["numbers"]), g["family"], g["country"], g["service"], g["words"] or g["sure"], g["by"], g["url"], g["aim"] + (", probably" if g["probably"] else ""), g["goal"], g["status"], "yes" if g["week"] else "", "yes" if g["new_ttp"] else "", g["path"], self.uk(g["path"]), "; ".join(g["hits"]), "yes" if g["most_active"] else "", g["seen"], g["first"], g["last"],
                                               g["year"], "; ".join(g["tools"]), g["last_url"], g["note"], g["reviewed"])])
        return "\ufeff" + buf.getvalue()


def _days(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def _seen(r):
    """When the attacks were last seen: a report often covers an earlier period."""
    return r.get("until") or r["date"]


def _cell(value):
    """Text from other people's sites must not run as a formula in a spreadsheet."""
    return "'" + value if isinstance(value, str) and value[:1] in ("=", "+", "-", "@") else value


# ---------- storage ----------

def saved(store):
    raw = store.get(KEY)
    if raw is None:
        return []
    try:
        rows = json.loads(raw)
        return [r for r in rows if {"id", "date", "source", "url", "title", "groups", "tools", "run"} <= set(r)]
    except (ValueError, TypeError):
        store.put(KEY + ".broken", raw)       # keep it for a person to look at
        return []


def add(store, new):
    """Add or replace reports, so a replay changes nothing."""
    if new:
        rows = {r["id"]: r for r in saved(store)}
        rows.update({r["id"]: r for r in new})
        store.put(KEY, json.dumps(sorted(rows.values(), key=lambda r: (r["date"], r["id"])), ensure_ascii=False).encode())


def drop_old(store, now, days):
    if days == "forever":
        return 0
    rows, oldest = saved(store), (now - timedelta(days=days)).date().isoformat()
    keep = [r for r in rows if r["date"] >= oldest]
    if len(keep) < len(rows):
        store.put(KEY, json.dumps(keep, ensure_ascii=False).encode())
    return len(rows) - len(keep)
