"""Safe educational URL validation, SSRF-guarded fetching, and readable text extraction."""

from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
import ipaddress
import socket
from typing import List, Optional, Tuple
from urllib.parse import urljoin, urlparse

import httpx

MAX_URL_RESPONSE_BYTES = 1 * 1024 * 1024  # 1 MB safety limit
MAX_EXTRACTED_URL_CHARS = 80_000
MAX_REDIRECTS = 3
FETCH_TIMEOUT_SECONDS = 10.0
ALLOWED_CONTENT_TYPES = {"text/html", "application/xhtml+xml", "text/plain"}
BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "ip6-localhost",
    "ip6-loopback",
    "metadata.google.internal",
    "169.254.169.254",
}


class UnsafeUrlError(Exception):
    """Raised when a URL fails scheme, hostname, or SSRF IP validation."""

    pass


class UrlFetchError(Exception):
    """Raised when fetching or extracting readable educational content fails."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class ExtractedUrlContent:
    """Extracted educational page text and metadata."""

    final_url: str
    page_title: Optional[str]
    content_type: str
    extracted_text: str
    extracted_characters: int


class _ReadableHTMLParser(HTMLParser):
    """Lightweight stdlib HTML-to-text extractor skipping scripts, styles, and boilerplate."""

    SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "footer", "aside"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._skip_depth = 0
        self._in_title = False
        self.title_parts: List[str] = []
        self.text_parts: List[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, Optional[str]]]) -> None:
        lower = tag.lower()
        if lower in self.SKIP_TAGS:
            self._skip_depth += 1
        elif lower == "title" and self._skip_depth == 0:
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        lower = tag.lower()
        if lower in self.SKIP_TAGS and self._skip_depth > 0:
            self._skip_depth -= 1
        elif lower == "title":
            self._in_title = False
        elif lower in {"p", "div", "li", "h1", "h2", "h3", "h4", "section", "article", "br", "tr"}:
            self.text_parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth > 0:
            return
        if self._in_title:
            self.title_parts.append(data)
        else:
            self.text_parts.append(data)


def _is_forbidden_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return bool(
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_public_http_url(raw_url: str, resolve_dns: bool = True) -> str:
    """Validate URL scheme, host, and resolved IP addresses to prevent SSRF."""
    candidate = (raw_url or "").strip()
    if not candidate:
        raise UnsafeUrlError("URL must not be empty.")
    if len(candidate) > 2048:
        raise UnsafeUrlError("URL exceeds maximum length of 2048 characters.")

    parsed = urlparse(candidate)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise UnsafeUrlError("Only http:// and https:// URLs are supported.")
    if parsed.username or parsed.password:
        raise UnsafeUrlError("URLs containing embedded credentials are not permitted.")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise UnsafeUrlError("URL must include a valid hostname.")
    if hostname in BLOCKED_HOSTNAMES or hostname.endswith((".localhost", ".local", ".internal")):
        raise UnsafeUrlError(f"Access to internal or local host '{hostname}' is blocked.")

    # Direct IP literal check
    try:
        ip_literal = ipaddress.ip_address(hostname)
        if _is_forbidden_ip(ip_literal):
            raise UnsafeUrlError(f"Access to private or reserved IP '{hostname}' is blocked.")
    except ValueError:
        # Hostname is a domain name; check DNS resolution when enabled
        if resolve_dns:
            try:
                port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
                addr_infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
            except socket.gaierror as exc:
                raise UrlFetchError(f"Could not resolve hostname '{hostname}'.", status_code=422) from exc

            for info in addr_infos:
                resolved_ip_str = info[4][0].split("%")[0]
                try:
                    resolved_ip = ipaddress.ip_address(resolved_ip_str)
                except ValueError:
                    continue
                if _is_forbidden_ip(resolved_ip):
                    raise UnsafeUrlError(
                        f"Resolved address '{resolved_ip_str}' for '{hostname}' is private or reserved."
                    )

    return candidate


def extract_readable_text_from_html(html_text: str) -> Tuple[Optional[str], str]:
    """Extract page title and normalized readable text from HTML."""
    parser = _ReadableHTMLParser()
    parser.feed(html_text)
    parser.close()

    title = " ".join("".join(parser.title_parts).split()).strip() or None
    raw_joined = unescape(" ".join(parser.text_parts))
    lines = [" ".join(line.split()).strip() for line in raw_joined.splitlines()]
    non_empty = [line for line in lines if line]
    cleaned = "\n".join(non_empty)
    if len(cleaned) > MAX_EXTRACTED_URL_CHARS:
        cleaned = cleaned[:MAX_EXTRACTED_URL_CHARS].rstrip()
    return title, cleaned


def fetch_and_extract_url(raw_url: str, resolve_dns: bool = True) -> ExtractedUrlContent:
    """Safely fetch an external educational URL and extract readable text."""
    current_url = validate_public_http_url(raw_url, resolve_dns=resolve_dns)

    headers = {
        "User-Agent": "TrustLearn-Educational-Verifier/1.0 (+offline-safe-fetch)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9",
    }

    with httpx.Client(
        timeout=FETCH_TIMEOUT_SECONDS,
        follow_redirects=False,
        headers=headers,
    ) as client:
        response: Optional[httpx.Response] = None
        for _ in range(MAX_REDIRECTS + 1):
            try:
                response = client.get(current_url)
            except httpx.TimeoutException as exc:
                raise UrlFetchError("Request timed out while fetching external URL.", status_code=504) from exc
            except httpx.HTTPError as exc:
                raise UrlFetchError(f"Failed to fetch external URL: {exc}", status_code=502) from exc

            if response.status_code in {301, 302, 303, 307, 308}:
                location = response.headers.get("location")
                if not location:
                    raise UrlFetchError("Redirect response missing Location header.", status_code=502)
                next_url = urljoin(current_url, location)
                current_url = validate_public_http_url(next_url, resolve_dns=resolve_dns)
                continue
            break
        else:
            raise UrlFetchError("Too many redirects while fetching external URL.", status_code=422)

    assert response is not None
    if response.status_code >= 400:
        raise UrlFetchError(
            f"External page returned HTTP {response.status_code} and could not be verified.",
            status_code=422,
        )

    raw_ct = (response.headers.get("content-type") or "text/html").split(";")[0].strip().lower()
    if raw_ct not in ALLOWED_CONTENT_TYPES:
        raise UrlFetchError(
            f"Unsupported content type '{raw_ct}'. Only HTML and plain-text educational pages are supported.",
            status_code=415,
        )

    content_bytes = response.content
    if len(content_bytes) > MAX_URL_RESPONSE_BYTES:
        raise UrlFetchError(
            f"External page exceeds maximum allowed size of {MAX_URL_RESPONSE_BYTES // 1024} KB.",
            status_code=413,
        )

    encoding = response.encoding or "utf-8"
    try:
        text_body = content_bytes.decode(encoding, errors="replace")
    except LookupError:
        text_body = content_bytes.decode("utf-8", errors="replace")

    if raw_ct == "text/plain":
        page_title = None
        extracted = "\n".join(" ".join(line.split()) for line in text_body.splitlines() if line.strip())
        if len(extracted) > MAX_EXTRACTED_URL_CHARS:
            extracted = extracted[:MAX_EXTRACTED_URL_CHARS].rstrip()
    else:
        page_title, extracted = extract_readable_text_from_html(text_body)

    if not extracted.strip():
        raise UrlFetchError("No readable educational text could be extracted from the supplied URL.", status_code=422)

    return ExtractedUrlContent(
        final_url=current_url,
        page_title=page_title,
        content_type=raw_ct,
        extracted_text=extracted,
        extracted_characters=len(extracted),
    )
