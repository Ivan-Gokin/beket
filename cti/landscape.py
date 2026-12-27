"""Who attacks Ukraine and with what, kept from the reports the pipeline collects. Fixed rules, no AI.

Every line rests on a report. config/landscape.yaml holds the starting list and the judgement whether a group picks its
victims or attacks anyone; config/my_landscape.yaml adds to it or overrules it. New reports are added by themselves.
"""
import csv
import io
import json
import re
from collections import Counter
from datetime import date, datetime, timedelta

import yaml

from . import clusters, language
from .parse import item_id
from .sources import CONFIG
from .topics import OPENING, REPEATED

KEY, PAGE, TABLE, LIST = "landscape/reports.json", "landscape/landscape.md", "landscape/groups.csv", "landscape/landscape.json"
AIMS = {"targeted": "Picks its victims", "mass": "Attacks anyone", "both": "Both", "unclear": "Not judged yet"}
ACTIVE, QUIET, WEEK = timedelta(days=183), timedelta(days=548), timedelta(days=7)

# Ukraine as the target, not as the country that arrests someone or is supported by someone.
NOISE = re.compile(r"(?:support\w*|aid|help\w*|sanction\w*|allies|solidarity)(?:\W+\w+){0,3}\W+Ukrain\w*|(?:war|invasion|aggression)\W+(?:\w+\W+)?Ukrain\w*"
                   r"|(?:pro-)?Ukrain\w*\W+(?:police|cyber ?police|authorities|court|prosecutors?|officials?|nationals?|hackers?|hacktivists?|man|woman|citizens? (?:was|were|is|charged|arrested)|law enforcement)", re.I)
ATTACK = r"(?:target\w*|attack\w*|against|hit(?:s|ting)?|struck|strik\w+|compromis\w+|infect\w+|aimed at|focus\w* on|victims?|phish\w*|spy\w*|espionage|wip(?:er|ed|es|ing)|breach\w*|deployed)"
AT_UKRAINE = re.compile(rf"\b{ATTACK}\b[^.!?\n]{{0,80}}?\bUkrain\w*|\bUkrain\w*[^.!?\n]{{0,60}}?\b(?:targeted|attacked|hit|compromised|victims?|breached|infected)\b"
                        r"|(?:атак\w*|проти|відношенні|спрямован\w*)[^.!?\n]{0,80}?\b[Уу]країн\w*", re.I)

INDICATORS = re.compile(r"\n\s*(?:Індикатори кіберзагроз|Графічні зображення|Indicators of (?:cyber threats|compromise))\s*:?\s*\n", re.I)
QUOTED = re.compile(r"\"[^\"\n]{0,200}\"|«[^»\n]{0,200}»|“[^”\n]{0,200}”|%[A-Z]+%\S*|\S*[\\/]\S*")
CAPITALS = re.compile(r"(?<![\w.#%$-])[A-Z][A-Z0-9]+(?:[.\-][A-Z0-9]+)*(?![\w#])")
SUFFIX = re.compile(r"\b[A-Z][A-Za-z0-9]*[a-z][A-Za-z0-9]*(?:Stealer|RAT|Loader|Wiper|Locker|Shell|Backdoor)\b")
CUE = re.compile(r"malware|backdoor|stealer|loader|wiper|\bRAT\b|implant|trojan|spyware|dropper|tool\b|downloader|ransomware", re.I)
NOT_TOOLS = set("""HTTP HTTPS JSON HTML SMTP IMAP NTLM BYOVD POWERSHELL VBSCRIPT JAVASCRIPT WINDOWS LINUX ANDROID MACOS TELEGRAM SIGNAL WHATSAPP
WIREGUARD EXCEL WORD OUTLOOK OFFICE MICROSOFT GOOGLE GMAIL CLOUDFLARE GITHUB DROPBOX PASTEBIN MSHTA WSCRIPT CSCRIPT REGSVR RUNDLL SCHTASKS CERTUTIL
SOFTWARE STARTUP SYSTEM CERT-UA CERT MIL.CERT-UA CSIRT SSSCIP TLP CLEAR AMBER NATO COREPER OWASP CISA MITRE UKR.NET UKRAINE UKRAINIAN RUSSIA RUSSIAN AES-CBC BASE64 BACHU
WEBDAV WEBSOCKET MQTT PYTHON NODE.JS JAVA PDF.EXE PDF.ZIP CLICKFIX URGENT WARNING UPDATE SHA256 SHA1 USER ACCOUNT CONTROL CROSS SITE SCRIPTING""".split())


def load_config(folder=CONFIG):
    """(starting reports, judgements, tool names, groups to leave out, CERT-UA's own ranking, threats not seen here yet, types of organisation)"""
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
            reports.append({"id": item_id(r["url"]), "date": r["date"].isoformat(), "source": r["source"], "url": r["url"], "title": r.get("title", ""),
                            "groups": r["groups"] or [], "tools": r.get("tools") or [], "run": "", "until": r.get("until", r["date"]).isoformat(), "new": r.get("new", "")})
        for g in data.get("groups") or []:
            if not isinstance(g, dict) or not g.get("name") or g.get("aim", "unclear") not in AIMS:
                raise SystemExit(f"{name}: a group needs a name, and its aim must be one of {', '.join(AIMS)}: {g}")
            if g.get("url") and not str(g["url"]).startswith("https://"):
                raise SystemExit(f"{name}: the address of who says so must start with https://: {g}")
            if unknown := set(g.get("hits") or []) - set(sectors):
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
    def __init__(self, rules, folder=CONFIG):
        self.rules = rules
        self.start, self.judged, self.tools, self.hide, self.ranking, self.elsewhere, self.sectors = load_config(folder)
        self.uk = language.load("uk", folder)
        self.clusters = clusters.Clusters(rules, folder)
        for tool in self.clusters.names:
            self.tools.setdefault(_fold(tool), tool)
        names = sorted({n for n in self.tools.values()} | {t for r in self.start for t in r["tools"]}, key=len, reverse=True)
        self.known = re.compile(r"(?<![\w.])(?:" + "|".join(f"{re.escape(n)}|{re.escape(n.upper())}" for n in names) + r")(?!\w)") if names else None

    # ---------- reading a report ----------

    def read(self, title, text, official):
        """(groups, tools) if the report describes an attack on Ukraine, otherwise None. official: written by CERT-UA."""
        if not official and not self.on_ukraine(title, text):
            return None
        in_title = [g for g in self.rules.groups_in(title)]
        groups = [g for g in (in_title or self.rules.about(title, text)[0]) if not self.left_out(g)]
        if not groups and (in_title or not official):
            tools = self.tools_in(title, text, official)
            return ([], tools) if tools and not in_title else None
        tools = self.tools_in(title, text, official)
        return (sorted(groups), tools) if groups or tools else None

    def on_ukraine(self, title, text):
        """Does the report describe an attack on Ukraine, not only mention the country?"""
        hits = [m.start() for m in AT_UKRAINE.finditer(NOISE.sub(" ", f"{title}\n{text}"))]
        return bool(hits) and (hits[0] <= OPENING or len(hits) >= REPEATED)

    def left_out(self, group):
        return group.casefold() in self.hide or self.rules.countries.get(group) == "UA"

    def tools_in(self, title, text, official):
        text, *indicators = INDICATORS.split(f"{title}\n{text}")
        found = {m[0]: 1 for m in self.known.finditer(text)} if self.known else {}
        clean = QUOTED.sub(" ", text)
        for m in SUFFIX.finditer(clean):
            if m[0].upper() not in NOT_TOOLS:
                found[m[0]] = 1
        if official:        # CERT-UA names the malware in brackets after a file
            found.update({n: 1 for part in indicators for n in re.findall(r"\(([A-Z][A-Z0-9-]{3,})\)", part) if n not in NOT_TOOLS})
        for m in CAPITALS.finditer(clean):        # CERT-UA writes every tool in capitals; others need a word such as "backdoor" nearby
            word = m[0]
            if (sum(c.isalpha() for c in word) < (4 if official else 6) or sum(c.isdigit() for c in word) > 2 or word in NOT_TOOLS
                    or word.startswith(("UAC-", "CVE-", "CERT-")) or self.rules.groups_in(word)):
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

    def rows(self, store, cert_ua=()):
        """All reports, oldest first: the starting list, what the pipeline added, and CERT-UA's own table."""
        merged = {r["id"]: r for r in self.start}
        for r in [*saved(store), *cert_ua]:
            known = merged.get(r["id"])
            merged[r["id"]] = {**known, "tools": [*known["tools"], *r["tools"]]} if known else r
        out = []
        for r in merged.values():
            groups = {name for g in r["groups"] for name in (self.rules.groups_in(g) or {g: 0})}
            groups = [g for g in groups if not self.left_out(g)]
            if groups or not r["groups"]:
                out.append({**r, "groups": sorted(groups), "tools": sorted({_fold(self.name_of(t)): self.name_of(t) for t in r["tools"]}.values(), key=str.casefold)})
        return sorted(out, key=lambda r: (r["date"], r["id"]))

    def table(self, rows, now):
        """One entry per group, most recently reported first."""
        numbers = {}
        for key, groups in self.rules.names.items():
            if re.fullmatch(r"uac-\d{4}", key) and len(groups) == 1:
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
            age = now.date() - date.fromisoformat(seen)
            judged = self.judged.get(group.casefold(), {})
            cited = judged if judged.get("url") else {}        # who is behind a group is shown only with a public source
            out.append({"group": group, "numbers": sorted(set(numbers.get(group, [])) - {group}), "country": self.rules.countries.get(group) or "",
                        "family": judged.get("family") or self.clusters.family.get(group, "none"),
                        "service": cited.get("service", ""), "sure": cited.get("sure", ""), "words": cited.get("words", ""), "by": cited.get("by", ""), "url": cited.get("url", ""),
                        "aim": judged.get("aim", "unclear"), "probably": bool(judged.get("probably")), "goal": judged.get("goal", ""), "note": judged.get("note", ""), "warn": judged.get("warn", ""), "reviewed": str(judged.get("reviewed", "")),
                        "status": "active" if age <= ACTIVE else "quiet" if age <= QUIET else "dormant", "most_active": group in ranked,
                        "path": judged.get("path", ""), "hits": judged.get("hits") or [], "seen": seen, "fresh": fresh[::-1],
                        "week": age <= WEEK, "new_ttp": any(now.date() - date.fromisoformat(f["date"]) <= WEEK for f in fresh),
                        "first": mine[0]["date"], "last": mine[-1]["date"], "last_url": mine[-1]["url"],
                        "year": sum(now.date() - date.fromisoformat(r["date"]) <= timedelta(days=365) for r in mine),
                        "tools": sorted(tools, key=lambda t: (tools[t], t), reverse=True)})
        return sorted(out, key=lambda g: (g["last"], g["most_active"], g["group"]), reverse=True)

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
            entry = {"name": g["group"], "uac": g["numbers"], "family": g["family"], "who": g["service"], "sure": g["words"] or g["sure"], "by": g["by"], "url": g["url"], "aim": g["aim"], "probably": g["probably"], "goal": g["goal"],
                     "hits": g["hits"], **path, "top": g["most_active"], "seen": g["seen"], "new": [[f["date"], f["what"], f["url"]] for f in g["fresh"]], "tools": g["tools"],
                     "reports": [[r["date"], r["url"], r["source"]] for r in reversed(rows) if g["group"] in r["groups"]], "reviewed": g["reviewed"]}
            groups.append({k: v for k, v in entry.items() if v})
        out = {"made": now.date().isoformat(), "sectors": {k: [v, self.uk(v)] for k, v in self.sectors.items()}, "families": {k: [v, self.uk(v)] for k, v in self.clusters.families.items()}, "groups": groups,
               "older": [[c["uac"], c["name"], c["uk"], c["family"], c["sure"], c["seen"], c["url"]] for c in (self.older(rows, now, released) if older is None else older)],
               "not_here_yet": [[e["name"], e["what"], e["date"].isoformat(), e["url"]] for e in (self.not_here_yet(rows) if elsewhere is None else elsewhere)]}
        return json.dumps(out, ensure_ascii=False, separators=(",", ":"))

    def older(self, rows, now, released=False):
        """Known clusters that no report in this list covers."""
        return [c for c in self.clusters.without_reports(self.table(rows, now)) if c["reviewed"] or not released]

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
        """Threats from elsewhere, newest first, without those a report has since tied to Ukraine."""
        seen = {n.casefold() for r in rows for n in (*r["groups"], *r["tools"])} | set(self.hide)
        return sorted((e for e in self.elsewhere if e["name"].casefold() not in seen), key=lambda e: e["date"], reverse=True)

    def page(self, rows, now, escape, known=()):
        table = self.table(rows, now)
        out = [f"# Who attacks Ukraine, {now:%d %B %Y}", "",
               f"{len(table)} groups from {len({r['url'] for r in rows})} public reports since {rows[0]['date'] if rows else 'today'}. Drafted by fixed rules; check a line against its report before you rely on it.", "",
               "A report shows that a group was active, not how active. Groups that nobody has written about lately can still be attacking."]
        out += ["", "## Active in the last 7 days", ""]
        out += [f"- **{escape(g['group'])}**{', new way of attacking' if g['new_ttp'] else ''}: {escape(g['path'])} (seen until {g['seen']}, [report]({g['last_url']}))" for g in table if g["week"]] or ["No report describes an attack from these days. That doesn't mean there were none."]
        for r in self.ranking[-1:]:
            out += ["", f"**Most active, {escape(r['period'])}, on CERT-UA data:** {escape(', '.join(r['most_active']))} ([{escape(r['source'])}]({r['url']})). They are marked ★ below."]
        older = self.older(rows, now)
        out += ["", "## By who is behind them", "", "Groups in bold have a report in this list. The others are older clusters of CERT-UA, with the last attack anyone described.", "", "| Behind it | Groups |", "| --- | --- |"]
        for key, name in self.clusters.families.items():
            here = [f"**{escape(g['group'])}**" for g in table if g["family"] == key]
            here += [f"[{', '.join(c['uac'])}]({c['url']}) {escape(c['name'])}" + (f", {c['seen']}" if c["seen"] else "") for c in older if c["family"] == key]
            if here:
                out.append(f"| {escape(name)} | {'; '.join(here)} |")
        if hints := self.clusters.hints(rows, known):
            out += ["", "### Tools that point to another cluster", "", "Each tool is known from one cluster only. That is a hint, not proof: tools get copied, sold and stolen. Record or reject the pair in `config/my_relations.yaml`.", ""]
            out += [f"- {escape(a or 'A report without a group')} and {escape(b)}: {escape(', '.join(tools))} ([{escape(r['source'])}, {r['date']}]({r['url']}))" for a, b, tools, r in hints]
        for aim, heading in (("targeted", "Picks its victims"), ("both", "Targeted and mass"), ("mass", "Attacks anyone in Ukraine"), ("unclear", "Not judged yet")):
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
            out += ["", "## Not reported in Ukraine yet, but could work here", "", "Our list has no Ukrainian report on these. That doesn't mean they never happened here.", ""]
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
        write.writerow(["group", "uac", "family", "country", "attributed_to", "how_sure", "attributed_by", "attribution_url", "aim", "goal", "status", "active_this_week", "new_ttp", "path", "path_uk", "goes_after", "most_active", "seen_until", "first_report", "last_report", "reports_12_months", "tools", "last_url", "note", "reviewed"])
        for g in self.table(rows, now):
            if released and not g["reviewed"]:
                continue
            write.writerow([_cell(v) for v in (g["group"], "; ".join(g["numbers"]), g["family"], g["country"], g["service"], g["words"] or g["sure"], g["by"], g["url"], g["aim"] + (", probably" if g["probably"] else ""), g["goal"], g["status"], "yes" if g["week"] else "", "yes" if g["new_ttp"] else "", g["path"], self.uk(g["path"]), "; ".join(g["hits"]), "yes" if g["most_active"] else "", g["seen"], g["first"], g["last"],
                                               g["year"], "; ".join(g["tools"]), g["last_url"], g["note"], g["reviewed"])])
        return "\ufeff" + buf.getvalue()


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
