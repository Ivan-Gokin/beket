"""How a brief reaches people through GitHub itself: a draft issue for the owner, a release for readers. No keys, no mail server.

This module only writes the texts, as JSON for GitHub's API. .github/deliver.sh sends them."""
import re

from . import language
from .site import MOVED, RUN_ID

ISSUE_LIMIT, RELEASE_LIMIT = 60_000, 120_000       # GitHub takes 65,536 and 125,000 characters
LINK = re.compile(r"(\]\(https?://[^()\s]+\))")
THREAD = re.compile(r"https?://(?:www\.)?github\.com(/[^/()\s]+/[^/()\s]+/(?:issues|pull|discussions|commit)/)")


def quiet(text):
    """Titles come from other people. In an issue or a release, "@name" would notify a stranger, "#5" would point at a thread of this repo,
    and a link to someone's issue would leave a note there. The words look the same afterwards."""
    parts = LINK.split(text)
    return "".join(THREAD.sub(r"https://redirect.github.com\1", p) if n % 2 else re.sub(r"([@#])(?=\w)", "\\1\u200b", p) for n, p in enumerate(parts))


def _stored(store, run_id, lang):
    """(title, the rest) of a stored brief."""
    body = store.get(f"brief/{run_id}.{lang}.md") if RUN_ID.fullmatch(run_id) else None
    if body is None:
        raise SystemExit(f"There is no brief {run_id}")
    first, _, rest = body.decode().partition("\n")
    return re.sub(r"\\(.)", r"\1", first.removeprefix("# ")), quiet(rest.strip())


def _fit(text, limit, more):
    if len(text) <= limit:
        return text
    return text[:text.rindex("\n", 0, limit - len(more) - 2)] + "\n\n" + more


def _file(repo, name):
    return f"https://github.com/{repo}/blob/data/brief/{name}.md"


def draft(store, run_id, repo, lang):
    """The issue in which the owner reads the draft and approves it."""
    _ = language.load(lang)
    title, body = _stored(store, run_id, lang)
    other = next(x for x in language.LANGUAGES if x != lang)
    links = f"[{_('Check list, for you')}]({_file(repo, run_id + '.check')}) · [{_('In the other language')}]({_file(repo, f'{run_id}.{other}')})"
    head = [f"<!-- brief {run_id} -->", _("**To publish it, add the label `approved`.** The brief then goes to the site and into a release that readers get by email. To leave it out, close this issue."), "",
            _("Editing this text changes nothing on the site."), "", links, "", "---", ""]
    whole = "\n".join(head) + "\n" + body
    return {"title": _("Draft: {title}").format(title=title), "body": _fit(whole, ISSUE_LIMIT, f"[{_('The rest is here')}]({_file(repo, f'{run_id}.{lang}')})"), "labels": ["brief"]}


def tag(run_id):
    return f"brief-{day(run_id)}"


def day(run_id):
    return f"{run_id[:4]}-{run_id[4:6]}-{run_id[6:8]}"


def release(store, run_id, repo, address=""):
    """The approved brief in both languages. GitHub mails it to everyone who watches the repo's releases."""
    names, parts = [], []
    for lang in reversed(language.LANGUAGES):
        _ = language.load(lang)
        title, body = _stored(store, run_id, lang)
        page = f"{address.rstrip('/')}/{MOVED[lang]}brief-{day(run_id)}.html"
        site = f" [{_('Read it on the site')}]({page})" if address else ""
        names.append(title)
        text = f"# {title}\n\n{_('Collected from public reports by fixed rules, read and approved by a person.')}{site}\n\n{body}"
        parts.append(_fit(text, RELEASE_LIMIT // 2, f"[{_('The rest is here')}]({_file(repo, f'{run_id}.{lang}')})"))
    return {"tag_name": tag(run_id), "name": " / ".join(names), "body": "\n\n---\n\n".join(parts) + "\n"}


def done(run_id, repo, lang, address="", released=True):
    """The last comment in the draft issue."""
    _ = language.load(lang)
    links = ([f"[{_('release')}](https://github.com/{repo}/releases/tag/{tag(run_id)})"] if released else []) + ([f"[{_('site')}]({address.rstrip('/')}/{MOVED[lang]}brief-{day(run_id)}.html)"] if address else [])
    return {"body": _("Approved and published.") + (f" {', '.join(links)}" if links else "")}
