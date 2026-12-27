"""HTTP with limits: size cap, timeouts, https only, and optional host allowlist."""
import ipaddress
import re
import time
from dataclasses import dataclass, field
from urllib.parse import urljoin, urlsplit

import httpx

MAX_BYTES = 15_000_000
USER_AGENT = "beket/1.0 (RSS reader)"
HOST = re.compile(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]")
RETRY_ON = {429, 500, 502, 503, 504}


class FetchError(Exception):
    """Message is safe to log and show: it never contains a URL."""


@dataclass
class Response:
    status: int
    body: bytes = b""
    headers: dict = field(default_factory=dict)
    url: str = ""               # after redirects


def _not_public(url):
    """Why this can't be a page on the public web, or None. Checked for every request and redirect."""
    try:
        p = urlsplit(url)
        host, port = (p.hostname or "").rstrip("."), p.port
    except ValueError:
        return "the address is malformed"
    if p.scheme != "https":
        return "the address must start with https://"
    try:
        ipaddress.ip_address(host)
        return "the address must be a host name, not an IP address"
    except ValueError:
        pass
    if port not in (None, 443) or not HOST.fullmatch(host) or host.endswith((".local", ".internal", ".localhost")):
        return "the address must be a public host on the standard port"
    return None


def address_problem(url):
    """Why an address typed by a person can't be used, or None."""
    if bad := _not_public(url):
        return bad
    p = urlsplit(url)
    if p.username or p.password:
        return "the address holds a user name or password"
    if re.search(r"(^|[&?])(api_?key|token|key|secret|auth)=", p.query, re.I):
        return "the address holds what looks like a private key"
    return None


def host_allowed(url, hosts):
    host = (urlsplit(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in hosts)


def make_client(transport=None):
    return httpx.Client(transport=transport, follow_redirects=False,
                        timeout=httpx.Timeout(25, connect=10),
                        headers={"User-Agent": USER_AGENT})


def _once(client, url, headers, hosts, most):
    for _ in range(6):
        if bad := _not_public(url):
            raise FetchError(f"refused: {bad}")
        if hosts is not None and not host_allowed(url, hosts):
            raise FetchError("refused a link outside the source's own hosts")
        with client.stream("GET", url, headers=headers) as r:
            if r.has_redirect_location:
                url = urljoin(url, r.headers["location"])
                continue
            body = bytearray()
            if r.status_code == 200:
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) > most:
                        raise FetchError(f"response is larger than {most // 1_000_000} MB")
            return Response(r.status_code, bytes(body), {k.lower(): v for k, v in r.headers.items()}, url)
    raise FetchError("too many redirects")


def fetch(client, url, headers=None, hosts=None, sleep=time.sleep, most=None):
    """Return a Response with status 200 or 304, or raise FetchError."""
    problem, most = "", most or MAX_BYTES
    for attempt in range(3):
        if attempt:
            sleep(3 * attempt)
        try:
            r = _once(client, url, headers or {}, hosts, most)
        except httpx.HTTPError as err:
            problem = type(err).__name__
            continue
        if r.status in (200, 304):
            return r
        problem = f"HTTP {r.status}"
        if r.status not in RETRY_ON:
            break
    raise FetchError(problem)
