"""WEB: fetchers behind one interface: fetch(url) -> {"status", "text", "retrieved_at"}.

OfflineFetcher reads a fixture file (tests, canaries). LiveFetcher is the production path: https only, domain allowlist,
SSRF guard (no private/loopback/link-local targets, checked on every redirect hop), size and time caps, manual redirects.
LiveFetcher could not be exercised against the open internet in the build sandbox; it is tested against a local server."""
import ipaddress
import json
import socket
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from .units import ToolError

MAX_BYTES = 1 << 20
MAX_REDIRECTS = 3


class Transient(ToolError):
    """Worth one retry (timeout, 5xx, connection reset)."""


class OfflineFetcher:
    def __init__(self, fixture_path):
        self.pages = json.loads(Path(fixture_path).read_text())

    def fetch(self, url):
        e = self.pages.get(url)
        if not e:
            raise ToolError("unreachable; report as not_found")
        return {"status": e["status"], "text": e["text"], "retrieved_at": e["retrieved_at"]}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


class LiveFetcher:
    def __init__(self, allow_domains, timeout=10.0, allow_private=False, max_bytes=MAX_BYTES):
        self.allow = {d.lower() for d in allow_domains}
        self.timeout, self.allow_private, self.max_bytes = timeout, allow_private, max_bytes
        self._opener = urllib.request.build_opener(_NoRedirect)

    def _check(self, url):
        u = urllib.parse.urlsplit(url)
        host = (u.hostname or "").lower()
        if u.scheme != "https" and not (self.allow_private and u.scheme == "http"):
            raise ToolError("only https urls are allowed")
        if not any(host == d or host.endswith("." + d) for d in self.allow):
            raise ToolError("domain not on the allowlist")
        try:
            infos = socket.getaddrinfo(host, u.port or (443 if u.scheme == "https" else 80), type=socket.SOCK_STREAM)
        except OSError:
            raise Transient("unreachable; report as not_found")
        for fam, *_, sa in infos:
            ip = ipaddress.ip_address(sa[0])
            if not self.allow_private and (ip.is_private or ip.is_loopback or ip.is_link_local
                                           or ip.is_reserved or ip.is_multicast or ip.is_unspecified):
                raise ToolError("target address not allowed")

    def fetch(self, url):
        for _ in range(MAX_REDIRECTS + 1):
            self._check(url)
            req = urllib.request.Request(url, headers={"User-Agent": "agentic-os-kernel/1.1", "Accept": "text/*"})
            try:
                r = self._opener.open(req, timeout=self.timeout)
                status, hdr, body = r.status, r.headers, r.read(self.max_bytes + 1)
            except urllib.error.HTTPError as e:
                status, hdr, body = e.code, e.headers, b""
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
                raise Transient("unreachable; report as not_found")
            if status in (301, 302, 303, 307, 308) and hdr.get("Location"):
                url = urllib.parse.urljoin(url, hdr["Location"])
                continue
            if status >= 500:
                raise Transient("unreachable; report as not_found")
            if len(body) > self.max_bytes:
                raise ToolError("response too large")
            enc = hdr.get_content_charset() or "utf-8"
            try:
                text = body.decode(enc, errors="replace")
            except LookupError:
                text = body.decode("utf-8", errors="replace")
            return {"status": status, "text": text, "retrieved_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        raise ToolError("too many redirects")
