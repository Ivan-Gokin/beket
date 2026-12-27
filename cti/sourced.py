"""Who the victims are, as the reports say it. Fixed rules, no AI, and no judgement of our own.

A field counts for a group only if a report on it has a sentence that names the field as a target. The sentence and the address stay with it.
The reports of the starting list are opened once for this, a few per run. Only the facts are kept."""
import json
import re

from . import knowledge, parse
from .content import WORDS
from .fetch import FetchError, fetch, host_allowed

KEY, VERSION = "reference/read.json", 7        # VERSION goes up when the rules should read everything again
PER_RUN, PAUSE, TRIES, BIGGEST = 12, 2, 3, 40_000_000
VICTIM, DISGUISE, NO_VICTIM, HOME, ABROAD = (WORDS(name) for name in ("victim", "disguise", "not_victims", "home", "abroad"))
SHOWN = 170         # characters of the sentence


def victims_in(title, text, about=None):
    """{field: the words it rests on}. about: a function that says whether a sentence is about the group; needed if a report covers several."""
    out = {}
    plain = re.sub(r"\.(?=\S)", "\u00b7", f"{title}\n{text}")          # dots inside names and addresses end no sentence
    for sentence in re.split(r"(?<=[.!?;])\s+|\n", plain):
        if len(sentence) > 900 or not VICTIM.search(sentence) or DISGUISE.search(sentence) or NO_VICTIM.search(sentence) or ABROAD.search(sentence) and not HOME.search(sentence) or about and not about(sentence):
            continue
        for field, words in knowledge.VICTIM_SECTORS.items():
            if field not in out and (m := words.search(sentence)):
                out[field] = _around(sentence.replace("\u00b7", "."), m.start(), m.end())
    return out


def _around(sentence, start, end):
    sentence = sentence.replace('"', "'")
    if len(sentence) > SHOWN:
        left = max(0, min(start - 60, len(sentence) - SHOWN))
        left = sentence.find(" ", left) + 1 if left else 0
        cut = sentence[left:left + SHOWN]
        sentence = ("... " if left else "") + (cut if left + SHOWN >= len(sentence) else cut[:cut.rfind(" ")] + " ...")
    return " ".join(sentence.split())


def saved(store):
    try:
        data = json.loads(store.get(KEY) or b"{}")
        return data["reports"] if data.get("version") == VERSION else {}
    except (ValueError, KeyError, TypeError, AttributeError):
        return {}


def read(store, client, land, techniques, skip, sleep):
    """Open some reports of the starting list. skip: hosts whose reports are read elsewhere. Returns how many were read."""
    from .ttps import of_text
    done, wanted, count = saved(store), {}, 0
    for r in land.start:
        if not host_allowed(r["url"], skip):
            wanted.setdefault(r["url"], set()).update(g for name in r["groups"] for g in (land.rules.groups_in(name) or {name: 0}))
    for url, groups in wanted.items():
        old = done.get(url) or {}
        if old.get("groups") == sorted(groups) or old.get("failed", 0) >= TRIES or count >= PER_RUN:
            continue
        count += 1
        sleep(PAUSE)
        try:
            body = fetch(client, url, sleep=sleep, most=BIGGEST).body
            pdf = body[:1024].lstrip().startswith(b"%PDF")
            title, text = "", parse.pdf_text(body)[0] if pdf else parse.html_to_text(body.decode("utf-8", "replace"), page=True)
            if not pdf:
                title = parse.describe(body)[0]
            if len(text) < 400:
                raise ValueError("too short")
        except (FetchError, ValueError, KeyError, TypeError):
            done[url] = {"failed": old.get("failed", 0) + 1}
            continue
        one = len(groups) == 1
        only = lambda g: lambda sentence: set(land.rules.groups_in(sentence)) == {g}
        done[url] = {"groups": sorted(groups), "victims": {g: v for g in sorted(groups) if (v := victims_in(title, text, None if one else only(g)))},
                     "sectors": knowledge.sectors_in(title, text), "ttps": of_text(title, text, techniques) if one else {}}
    if count:
        store.put(KEY, json.dumps({"version": VERSION, "reports": done}, ensure_ascii=False, indent=0).encode())
    return count


def add_to(rows, store):
    """Put what was read next to the starting list's rows."""
    known = saved(store)
    out = []
    for r in rows:
        k = known.get(r["url"]) or {}
        if k.get("groups") and len(r["groups"]) == 1:
            r = {**r, "victims": {**k["victims"].get(r["groups"][0], {}), **(r.get("victims") or {})}, "sectors": r.get("sectors") or k["sectors"], "ttps": {**(k["ttps"] if len(k["groups"]) == 1 else {}), **(r.get("ttps") or {})}}
        elif k.get("groups"):
            r = {**r, "victims_by": k["victims"]}           # one report on many groups: each keeps its own sentence
        out.append(r)
    return out
