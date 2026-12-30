"""Commands: run, check-feeds, check-config, add-source, add-report, replay. See the README."""
import argparse
import json
import logging
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx

from . import brief, bulletin, cleanup, deliver, facts, girs, knowledge, landscape, language, material, newcopy, parse, pipeline, readings, relations, reports, site, sources as catalog, team, topics, ttps
from .content import PLACE
from .fetch import FetchError, fetch, make_client
from .sources import load_config
from .store import open_store

log = logging.getLogger("cti")


def cmd_run(args):
    sources, ignore = load_config()
    knowledge.check(landscape.load_config()[1].values())
    relations.load()
    girs.load()
    language.load("uk")
    topics.load_rules()         # a mistake in the settings should stop the run now, not halfway
    cleanup.load_cadence()
    site.settings()
    store = open_store()
    with make_client() as client:
        run_id, failures = pipeline.run(store, client, sources, ignore)
        print(f"Run {run_id}: {len(failures)} of {len(sources)} sources failed")
        for sid, why in failures.items():
            print(f"  {sid}: {why}")
        weekly = args.weekly and brief.due(pipeline.load_state(store), pipeline.run_time(run_id), cleanup.load_cadence())
        if args.brief or weekly:
            publish_brief(store, client, sources, run_id, not weekly)
        else:           # the lists and the history of techniques stay fresh between briefs
            write_landscape(store, pipeline.run_time(run_id))
    if len(failures) > len(sources) / 2:
        raise SystemExit("More than half of the sources failed")


def publish_brief(store, client, sources, run_id, on_demand=False):
    state, needs = pipeline.load_state(store), girs.Requirements()
    seen = brief.period(state, run_id, on_demand)
    land, attacks, links, described = write_landscape(store, pipeline.run_time(run_id))
    briefs = {lang: brief.build(store, seen, run_id, needs, lang, land, attacks, described) for lang in language.LANGUAGES}
    check = brief.to_check(store, seen, sources, run_id, needs, land, attacks, links)
    for lang, content in briefs.items():
        store.put(f"brief/{run_id}.{lang}.md", brief.to_markdown(content).encode())
    store.put(f"brief/{run_id}.check.md", brief.to_markdown(check=check, title="For you to check").encode())
    mine = briefs[cleanup.load_settings()[1]]
    page = brief.to_markdown(mine) + ("\n" + brief.to_markdown(check=check, title="For you to check") if check else "")
    store.put("README.md", page.encode())       # GitHub shows it when you open the data branch
    summary(page)
    text = brief.to_text(mine) + ("\nFOR YOU TO CHECK\n\n" + brief.to_text(check=check) if check else "")
    token, chat = os.environ.get("TELEGRAM_BOT_TOKEN"), os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat:
        brief.send_telegram(client, token, chat, text)
    else:
        print(text)
    brief.remember(store, seen, run_id, briefs["en"], attacks)
    # Only now: if sending failed, the next run tries again with the same items.
    if not (on_demand and state.get("last_brief")):        # one on demand never shortens or replaces the weekly one
        state["last_brief"] = run_id
    pipeline.save_state(store, state)
    if on_demand or cleanup.wants_issue():
        output("brief", run_id)
    try:
        keep = cleanup.load_keep()
        landscape.drop_old(store, pipeline.run_time(run_id), keep["landscape"])
        keys = cleanup.clean(store, state, pipeline.run_time(run_id), keep)
        print(f"Deleted {len(keys)} old files")
    except Exception as err:        # never lose a run over housekeeping; the brief warns if this keeps happening
        print(f"Old data was not deleted: {type(err).__name__}")
        state.setdefault("cleaned", pipeline.run_time(run_id).isoformat())
    pipeline.save_state(store, state)


def cmd_start(args):
    print("\n".join(["This copy is yours now:", *(f"- {line}" for line in newcopy.start(args.repo)), "", "Next: docs/copy.md"]))


def cmd_material(args):
    store, now = open_store(), datetime.now(timezone.utc)
    if not store.list("items/"):
        raise SystemExit("There is no data here. Put the data branch into the folder data, or set CTI_LOCAL_DIR")
    with make_client() as client:
        found = material.build(store, now, girs.Requirements(), load_config()[0], None if args.offline else client)
    newest = max(k.rsplit("/", 1)[1][:-8] for k in store.list("items/") if k.endswith(".parquet"))
    found["collected"] = f"{pipeline.run_time(newest):%Y-%m-%d %H:%M} UTC"
    Path(args.file).write_text(json.dumps(found, ensure_ascii=False, indent=1), "utf-8")
    print(f"Wrote {args.file}: {', '.join(f'{g} {len(r)}' for g, r in found['reports'].items())} reports, {len(found['flaws'])} flaws, {len(found['only_in_the_news'])} news without an original. Collected until {found['collected']}")


def cmd_bulletin(args):
    days = [args.day] if args.day else bulletin.days()
    for day in days:
        bulletin.load(day)
    print(f"{len(days)} bulletins are fine")


def cmd_clean(args):
    store = open_store()
    if args.texts:
        rules = topics.load(store)
        n = team.strip(store, landscape.Landscape(rules), team.Techniques(), relations.Links(rules))
        keys = [k for k in store.list("raw/")]
        for key in keys:
            store.delete(key)
        pipeline.shorten(store)
        write_landscape(store, datetime.now(timezone.utc))
        print(f"Removed {len(keys)} files with downloaded pages and the texts of {n} {PLACE.team} reports. Their facts and links stay")
        return
    state, now, keep = pipeline.load_state(store), datetime.now(timezone.utc), cleanup.load_keep()
    if args.delete:
        keys = cleanup.clean(store, state, now, keep)
        pipeline.save_state(store, state)
    else:
        keys = cleanup.old_files(store, state, now, keep)
    for key in keys:
        print(f"  {key}")
    print(f"{len(keys)} old files {'deleted' if args.delete else 'would be deleted. Add --delete to do it.'}")


def write_landscape(store, now):
    """Rebuild the lists from all reports. Returns the landscape, its reports, the links, and the national team's reports with their techniques."""
    rules, reports_, techniques = topics.load(store), team.saved(store), team.Techniques()
    land, links = landscape.Landscape(rules), relations.Links(rules)
    if reports_:
        store.put(team.TABLE, team.sheet(reports_, land, techniques).encode())
    attacks = land.rows(store, team.for_landscape(reports_, land, links, techniques))
    store.put(landscape.PAGE, (land.page(attacks, now, brief.escape, links.known) + links.page(attacks, brief.escape)).encode())
    store.put(landscape.TABLE, land.sheet(attacks, now).encode())
    store.put(landscape.LIST, land.compact(attacks, now).encode())
    store.put(relations.TABLE, links.sheet().encode())
    ttps.update(store, attacks, ttps.Attack(), now.date().isoformat())
    described = [{**r, "techniques": f["techniques"], "groups": (f["read"] or ([],))[0], "people": f["people"], "cves": f["cves"]}
                 for r in reports_ for f in [team.facts(r, land, techniques, links)]]
    store.put(facts.KEY, facts.text(facts.build(land, attacks, described, topics.directory(store), links, now)).encode())
    return land, attacks, links, described


def cmd_landscape(args):
    store = open_store()
    land, attacks, links, _ = write_landscape(store, datetime.now(timezone.utc))
    if args.released:       # for others to see: only the lines a person has approved
        now = datetime.now(timezone.utc)
        for key, body, lines in ((landscape.TABLE, sheet := land.sheet(attacks, now, True), sheet.count("\n") - 1), (landscape.LIST, land.compact(attacks, now, True), sheet.count("\n") - 1),
                                 (relations.TABLE, linked := links.sheet(True), linked.count("\n") - 1)):
            path = Path(args.folder) / key.replace("/", "_")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, "utf-8")
            print(f"Wrote {path}: {lines} approved entries")
        return
    for key in (landscape.PAGE, landscape.TABLE, landscape.LIST, relations.TABLE, team.TABLE):
        if (body := store.get(key)) is None:
            print(f"The {PLACE.team} table is still empty: the collection fills it")
            continue
        path = Path(args.folder) / key.replace("/", "_")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        print(f"Wrote {path}")


def summary(markdown):
    if path := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(path, "a", encoding="utf-8") as f:
            f.write(markdown)


def output(name, value):
    """Tell the next steps of the workflow."""
    if path := os.environ.get("GITHUB_OUTPUT"):
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"{name}={value}\n")


def verdict(thing, results, accept_warnings):
    """Print the results of a check, and stop unless the thing may be added."""
    marks = {"stop": "STOP", "warn": "WARN", "ok": "ok  "}
    print("\n".join(f"{marks[level]}  {text}" for level, text in results))
    summary("\n".join(["## Check", "", "| | Result |", "| --- | --- |"]
                      + [f"| {marks[level].strip()} | {brief.escape(text)} |" for level, text in results]) + "\n")
    if thing is None:
        raise SystemExit("Not added")
    if any(level == "warn" for level, _ in results) and not accept_warnings:
        raise SystemExit("Not added because of the warnings. If you have looked at them, run again with --accept-warnings")


def cmd_config(args):
    topics.load_rules()
    cleanup.load_cadence()
    knowledge.check(landscape.load_config()[1].values())
    relations.load()
    girs.load()
    language.load("uk")
    team.Techniques()
    site.settings()
    site.load_texts()
    known = ttps.Attack().techniques
    if unknown := {t for r in landscape.load_config()[0] for t in r["ttps"]} - set(known):
        raise SystemExit(f"landscape.yaml: {', '.join(sorted(unknown))} is not in attack.yaml")
    if unknown := {t for g in readings.load(landscape.load_config()[6]).values() for r in g.values() for t in (*r["did"], *r["can"])} - set(known):
        raise SystemExit(f"readings.yaml: {', '.join(sorted(unknown))} is not in attack.yaml")
    readings.activity()
    print(f"The content is fine: {len(load_config()[0])} sources in use")


def cmd_add(args):
    sources, ignore = load_config()
    shared = catalog._read(catalog.CONTENT / "sources.yaml")
    known = {s["id"]: s for s in shared + sources}       # switched-off sources count as known too
    with make_client() as client:
        entry, results = catalog.inspect(client, args.url, list(known.values()), ignore, why=args.why, sid=args.id,
                                         section=args.section, article=args.article, only=args.only)
    verdict(entry, results, args.accept_warnings)
    if args.dry_run:
        print(f"Would be added as {entry['id']}")
        return
    catalog.append(entry)
    print(f"Added {entry['id']} to content/my_sources.yaml with grade F")


def cmd_report(args):
    sources, ignore = load_config()
    store = open_store()
    text = sys.stdin.read() if args.text == "-" else args.text
    with make_client() as client:
        record, results = reports.inspect(client, args.url, sources, pipeline.load_state(store), ignore, text=text,
                                          found_at=args.found_at, when=args.date, title=args.title)
    verdict(record, results, args.accept_warnings)
    if args.dry_run:
        print("Would be added")
        return
    if store.public and record["reader"] == "pasted":
        raise SystemExit("This repo is public, so a pasted text can't be kept. Add the report by its address, or list it in content/my_landscape.yaml")
    reports.queue(store, record)
    print("Added. The next run files it, and it will be in the next list")


def cmd_check(args):
    sources, _ = load_config()
    bad = 0
    with make_client() as client:
        for s in sources:
            try:
                url = s["url"] + ("?cve=CVE-2021-44228" if s["kind"] == "epss" else "")
                body = fetch(client, url).body
                if s["kind"] in pipeline.LISTS:
                    items = parse.items_of(s, body)
                    dates = [i["published_at"] for i in items if i["published_at"]]
                    note = f"{len(items)} items, newest {max(dates):%Y-%m-%d}" if dates else f"{len(items)} items, no dates"
                else:
                    note = f"{len(parse.parse_epss(body) if s['kind'] == 'epss' else pipeline._parse(s, body))} entries"
                print(f"ok    {s['id']:<18} {note}")
            except (FetchError, ValueError, KeyError) as err:
                bad += 1
                print(f"FAIL  {s['id']:<18} {err}")
    if bad:
        raise SystemExit(f"{bad} of {len(sources)} sources need attention")


def cmd_site(args):
    store = open_store()
    pages = site.Site(store, topics.load(store), datetime.now(timezone.utc), args.preview, address=args.address)
    if pages.empty() and not pages.method_shelf():       # the address should open from the first day, and say what is going on
        print("Nothing is approved yet, so the site has one page that says so. See \"Publish a site\" in the README, or add --preview to look at everything")
    count = pages.write(args.folder)
    print(f"Wrote {count} files to {args.folder}: {len(pages.table)} groups, {len(pages.links)} links, {len(pages.issues)} bulletins" + (". This is a preview, don't publish it" if args.preview else ""))


def cmd_approve(args):
    run_id = site.approve(open_store(), args.run_id, args.take_down)
    output("brief", run_id)
    print(f"Brief {run_id} {'is off the site' if args.take_down else 'is approved'}. The next build of the site shows it")


def cmd_letter(args):
    repo, lang = os.environ.get("GITHUB_REPOSITORY", "me/copy"), cleanup.load_settings()[1]
    if args.kind == "draft":
        letter = deliver.draft(open_store(), args.run_id, repo, lang)
    elif args.kind == "release":
        letter = deliver.release(open_store(), args.run_id, repo, args.address)
    else:
        letter = deliver.done(args.run_id, repo, lang, args.address, args.released)
    print(json.dumps(letter, ensure_ascii=False))


def cmd_replay(args):
    sources, ignore = load_config()
    items, iocs = pipeline.replay(open_store(), sources, ignore, args.run_id)
    print(f"Rebuilt {args.run_id}: {items} items, {iocs} IOCs")


def ping(suffix=""):
    if url := os.environ.get("HEARTBEAT_URL"):
        try:
            httpx.get(url.rstrip("/") + suffix, timeout=10)
        except httpx.HTTPError as err:
            log.warning("heartbeat not sent: %s", type(err).__name__)


def main(argv=None):
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)     # its INFO lines would print secret URLs
    ap = argparse.ArgumentParser(prog="python -m cti")
    sub = ap.add_subparsers(required=True)
    p = sub.add_parser("run", help="collect once")
    p.add_argument("--weekly", action="store_true", help="also write the weekly brief if its day and time have come")
    p.add_argument("--brief", action="store_true", help="write a brief on the last 7 days now")
    p.set_defaults(func=cmd_run, beat=True)
    sub.add_parser("check-feeds", help="test every address without saving anything").set_defaults(func=cmd_check, beat=False)
    sub.add_parser("check-config", help="look for mistakes in the content folder, offline").set_defaults(func=cmd_config, beat=False)
    p = sub.add_parser("add-source", help="test a new source and add it to my_sources.yaml")
    p.add_argument("url", help="address of the feed, or of a page that names one")
    p.add_argument("--why", required=True, help="one line on what this source gives you")
    p.add_argument("--section", choices=catalog.SECTIONS, default="research")
    p.add_argument("--only", default="", help="keep only links with this in their path, such as /research/; "
                   "also watches a page that has no feed")
    p.add_argument("--id", help="short name; made from the host if left out")
    p.add_argument("--article", choices=("feed", "page", "none"), help="how to read articles; found by testing if left out")
    p.add_argument("--accept-warnings", action="store_true", help="add it despite warnings")
    p.add_argument("--dry-run", action="store_true", help="test only")
    p.set_defaults(func=cmd_add, beat=False)
    p = sub.add_parser("add-report", help="test one report and add it: a page, a PDF, a Mastodon post, or pasted text")
    p.add_argument("url", help="address of the report")
    p.add_argument("--found-at", default="", help="where you came across it, such as a LinkedIn post")
    p.add_argument("--text", default="", help="the text, if the page can't be read; - reads it from standard input")
    p.add_argument("--date", type=date.fromisoformat, help="publication date, such as 2026-12-24")
    p.add_argument("--title", default="")
    p.add_argument("--accept-warnings", action="store_true", help="add it despite warnings")
    p.add_argument("--dry-run", action="store_true", help="test only")
    p.set_defaults(func=cmd_report, beat=False)
    p = sub.add_parser("landscape", help=f"save who attacks {PLACE.country} and the {PLACE.team} table to a folder")
    p.add_argument("folder", nargs="?", default="landscape")
    p.add_argument("--released", action="store_true", help="only the groups and links with a \"reviewed\" date")
    p.set_defaults(func=cmd_landscape, beat=False)
    p = sub.add_parser("site", help="build the public site from what is approved")
    p.add_argument("folder", nargs="?", default="public")
    p.add_argument("--preview", action="store_true", help="include everything, approved or not, with a warning on each page")
    p.add_argument("--address", default="", help="where the site will be, such as https://name.github.io/repo; needed for the RSS feeds")
    p.set_defaults(func=cmd_site, beat=False)
    p = sub.add_parser("approve", help="approve a weekly brief for the site, the newest unless you name one")
    p.add_argument("run_id", nargs="?", default="", help="such as 20261228T051700Z")
    p.add_argument("--take-down", action="store_true", help="take it off the site again")
    p.set_defaults(func=cmd_approve, beat=False)
    p = sub.add_parser("letter", help="write a brief as a draft issue or a release, in JSON for GitHub's API")
    p.add_argument("kind", choices=("draft", "release", "done"))
    p.add_argument("run_id")
    p.add_argument("--address", default="", help="where the site is, if it is up")
    p.add_argument("--released", action="store_true", help="for done: there is a release to point at")
    p.set_defaults(func=cmd_letter, beat=False)
    p = sub.add_parser("material", help="collect what the weekly bulletin is written from, as JSON, from the data already stored")
    p.add_argument("file", nargs="?", default="material.json")
    p.add_argument("--offline", action="store_true", help="don't read the CVE records")
    p.set_defaults(func=cmd_material, beat=False)
    p = sub.add_parser("start", help="make a fresh copy your own: takes out the first owner's approvals, settings and bulletins")
    p.add_argument("repo", help="your repository, such as me/my-copy")
    p.set_defaults(func=cmd_start, beat=False)
    p = sub.add_parser("check-bulletin", help="look for mistakes in a bulletin before it goes to the site")
    p.add_argument("day", nargs="?", default="", help="such as 2026-12-31; all of them if left out")
    p.set_defaults(func=cmd_bulletin, beat=False)
    p = sub.add_parser("clean", help="show which stored files are past their time; --delete removes them")
    p.add_argument("--delete", action="store_true")
    p.add_argument("--texts", action="store_true", help="remove every stored text of other people: needed before a private copy becomes public")
    p.set_defaults(func=cmd_clean, beat=False)
    p = sub.add_parser("replay", help="rebuild one run's tables from raw data")
    p.add_argument("run_id")
    p.set_defaults(func=cmd_replay, beat=False)
    args = ap.parse_args(argv)
    try:
        args.func(args)
    except BaseException as err:
        if args.beat:
            ping("/fail")
        if isinstance(err, FetchError):
            sys.exit(str(err))
        raise
    if args.beat:
        ping()


if __name__ == "__main__":
    main()
