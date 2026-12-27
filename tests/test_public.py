"""A public repo: the same results, but nobody else's texts in the data."""
import csv
import gzip
import io
import json
from datetime import timedelta

import httpx
import pyarrow.parquet as pq
import pytest

from cti import __main__ as cli, brief, certua, landscape, pipeline, relations, reports, topics
from cti.fetch import make_client
from cti.store import LocalStore, open_store
from test_landscape import CERT, NOW, Archive, run
from test_run import SOURCES
from test_topics import BODY  # noqa: F401

LONG = "Confidential prose of the vendor. " * 40


def everything(store):
    """All stored bytes, with tables and packed bodies opened."""
    out = []
    for key in store.list(""):
        raw = store.get(key)
        out.append(json.dumps(pq.read_table(io.BytesIO(raw)).to_pylist(), default=str, ensure_ascii=False) if key.endswith(".parquet") else raw.decode())
    return "\n".join(out)


def collect(folder, public, times=3):
    store, web = LocalStore(folder, public), Archive()
    web.pages["https://blog.test/new"] = f"<html><article><p>{LONG}APT28 attacks Ukraine with the NEWTOAD backdoor. C2 evil-c2[.]com</p></article></html>"
    for n in range(times):
        run_id = run(store, web, NOW + timedelta(hours=12 * n))
        with make_client(httpx.MockTransport(web)) as client:
            cli.publish_brief(store, client, SOURCES + [CERT], run_id)
    return store


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    for name in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "GITHUB_STEP_SUMMARY"):
        monkeypatch.delenv(name, raising=False)


def test_same_results_without_the_texts(tmp_path):
    private, public = collect(tmp_path / "a", False), collect(tmp_path / "b", True)
    texts = [r["text"] for r in certua.saved(private)]
    assert len(texts) > 20 and all(len(t) > 200 for t in texts)
    assert private.list("raw/") and not public.list("raw/")
    kept = everything(public)
    assert "Confidential prose of the vendor. " * 12 not in kept and not any(t[:400] in kept or t[-200:] in kept for t in texts) and '"text": ' not in kept
    for key in ("landscape/groups.csv", "landscape/landscape.json", "landscape/landscape.md", "landscape/relations.csv", "brief/links.csv"):
        assert private.get(key) == public.get(key), key
    briefs = [k for k in private.list("brief/") if k.endswith(".md")]
    assert len(briefs) == 9 and all(private.get(k) == public.get(k) for k in briefs)
    rows = lambda s: [{k: v for k, v in r.items() if k != "report_text"} for r in csv.DictReader(io.StringIO(s.get(certua.TABLE).decode().lstrip("\ufeff")))]
    assert rows(private) == rows(public) and rows(public)[0]["ttps_mapped"]


def test_a_private_copy_can_become_public(tmp_path, monkeypatch, capsys):
    store = collect(tmp_path, False)
    today = lambda: {k: v for k, v in json.loads(store.get("landscape/landscape.json")).items() if k != "made"}
    before = today()
    monkeypatch.setattr(cli, "open_store", lambda: LocalStore(tmp_path, True))
    cli.main(["clean", "--texts"])
    assert "texts of 23 CERT-UA reports" in capsys.readouterr().out
    assert not store.list("raw/") and '"text": ' not in everything(store) and today() == before
    assert max(len(i["summary"]) for i in pipeline.read_tables(store, "items")) <= 300
    run(LocalStore(tmp_path, True), Archive(), NOW + timedelta(days=3))         # and it goes on collecting
    assert '"text": ' not in everything(store) and not store.list("raw/")


def test_a_public_store_never_takes_a_text(tmp_path):
    with pytest.raises(ValueError):
        certua.add(LocalStore(tmp_path, True), [certua.row(5, "t", "text", NOW)])


def test_an_added_report_is_read_again(tmp_path, monkeypatch):
    page = f"<html><head><title>APT28 malware report</title></head><article><p>{LONG}malware C2 evil-c2[.]com</p></article></html>"
    web, store = Archive(), LocalStore(tmp_path, True)
    web.pages["https://vendor.test/r"] = page
    with make_client(httpx.MockTransport(web)) as client:
        record, _ = reports.inspect(client, "https://vendor.test/r", SOURCES, pipeline.load_state(store), now=NOW, sleep=lambda s: None)
    reports.queue(store, record)
    assert "body_gz_b64" in record and "body_gz_b64" not in everything(store)
    web.pages["https://vendor.test/r"] = 404                                     # not readable right now: it waits
    run(store, web, NOW)
    assert store.list("inbox/")
    web.pages["https://vendor.test/r"] = page
    run(store, web, NOW + timedelta(hours=12))
    row = next(i for i in pipeline.read_tables(store, "items") if i["url"] == "https://vendor.test/r")
    assert row["ioc_count"] == 1 and len(row["summary"]) <= 300 and not store.list("inbox/") and "Confidential prose of the vendor. " * 12 not in everything(store)


def test_pasted_text_is_refused(tmp_path, monkeypatch):
    store = LocalStore(tmp_path, True)
    monkeypatch.setattr(cli, "open_store", lambda: store)
    with pytest.raises(SystemExit, match="public"):
        cli.main(["add-report", "https://vendor.test/x", "--text", "APT28 malware " * 20, "--accept-warnings"])
    assert not store.list("inbox/")


def test_the_store_knows_from_the_environment(tmp_path):
    assert open_store({"CTI_LOCAL_DIR": str(tmp_path), "CTI_PUBLIC": "1"}).public and not open_store({"CTI_LOCAL_DIR": str(tmp_path)}).public
