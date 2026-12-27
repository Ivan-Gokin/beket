"""Pull CVEs, ATT&CK IDs, cluster numbers and IOCs out of text, with no AI."""
import re
from functools import lru_cache
from urllib.parse import urlsplit

from iocsearcher.searcher import Searcher
from pymispwarninglists import WarningLists

from .content import PLACE

NETWORK = {"ip4", "ip6", "fqdn", "url"}
HASHES = {"md5", "sha1", "sha256"}
TYPE_NAMES = {"ip4": "ipv4", "ip6": "ipv6", "fqdn": "domain"}
NEVER_IOC = ("rfc 1918", "rfc 5735", "rfc 6598", "rfc 5771", "empty files", "benign files")
MAX_CHARS = 400_000

searcher = Searcher()


@lru_cache(maxsize=2)
def _warnings(slow):
    return WarningLists(slow_search=slow)


@lru_cache(maxsize=50_000)
def warning_hits(value, slow=True):
    """Slow search is needed for IP ranges and subdomains; exact lookup is enough for hashes."""
    return tuple(sorted({w.name for w in _warnings(slow).search(value)}))


def is_ignored(host, ignore):
    host = host.lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in ignore)


def extract(text, ignore=frozenset(), own_hosts=()):
    """Return {"cves", "ttps", "uacs", "iocs"}.

    Every IOC has a status:
      ioc      hashes, and network values the author defanged on purpose
      review   the same, but a warning list or the ignore list knows the host
      mention  a network value written plainly: usually a reference or a file name
    """
    text = text[:MAX_CHARS]
    out = {"cves": set(), "ttps": set(), "uacs": set(PLACE.numbers.findall(text)), "iocs": []}
    found = {}
    for m in searcher.search_matches(text, NETWORK | HASHES | {"cve", "ttp"}):
        if m.name == "cve":
            out["cves"].add(m.value.upper())
        elif m.name == "ttp":
            out["ttps"].add(m.value.upper())
        else:
            # Lowercase everything except URLs, whose paths are case-sensitive.
            value = m.value if m.name == "url" else m.value.lower()
            key = (m.name, value)
            found[key] = found.get(key, False) or bool(m.defanged)

    skip_hosts = frozenset(ignore) | frozenset(own_hosts)
    for (name, value), defanged in found.items():
        host = (urlsplit(value).hostname or "") if name == "url" else value
        flags = []
        if name in NETWORK:
            if name != "url" and is_ignored(host, skip_hosts):
                continue
            if not defanged:
                if not is_ignored(host, skip_hosts):
                    out["iocs"].append(_row(name, value, "mention", []))
                continue
            if is_ignored(host, skip_hosts):
                flags.append("on the ignore list")
        hits = warning_hits(host, slow=name in NETWORK)
        if any(k in h.lower() for h in hits for k in NEVER_IOC):
            continue
        flags += hits
        out["iocs"].append(_row(name, value, "review" if flags else "ioc", flags))

    out["iocs"].sort(key=lambda r: (r["type"], r["value"]))
    return {**out, **{k: sorted(out[k]) for k in ("cves", "ttps", "uacs")}}


def _row(name, value, status, flags):
    return {"type": TYPE_NAMES.get(name, name), "value": value, "status": status, "flags": flags}


def defang(value):
    """Make an IOC safe to show: hxxps://evil[.]com/path."""
    if "://" not in value:
        return value.replace(".", "[.]")
    scheme, rest = value.split("://", 1)
    host, slash, path = rest.partition("/")
    return f"{scheme.replace('http', 'hxxp')}://{host.replace('.', '[.]')}{slash}{path}"
