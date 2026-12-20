"""Tests for Milestone 4: SSRF-guarded external URL verification and HTML extraction."""

from fastapi.testclient import TestClient
import httpx
import pytest

from backend.main import app
from backend.services.url_verification_service import (
    UnsafeUrlError,
    extract_readable_text_from_html,
    validate_public_http_url,
)


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://localhost:8000/secret",
        "http://127.0.0.1/admin",
        "http://10.0.0.5/internal",
        "http://172.16.0.1/internal",
        "http://192.168.1.1/router",
        "http://169.254.169.254/latest/meta-data/",
        "http://[::1]/loopback",
        "file:///etc/passwd",
        "ftp://example.edu/notes.txt",
        "https://user:pass@example.edu/resource",
        "http://service.internal/api",
    ],
)
def test_ssrf_url_validator_blocks_unsafe_targets(bad_url: str) -> None:
    with pytest.raises(UnsafeUrlError):
        validate_public_http_url(bad_url, resolve_dns=False)


def test_url_endpoint_blocks_localhost_and_private_ip() -> None:
    client = TestClient(app)
    res_local = client.post("/api/v1/verify/url", json={"url": "http://localhost:8000/api/v1/health"})
    assert res_local.status_code == 400
    assert "blocked" in res_local.json()["detail"].lower()

    res_priv = client.post("/api/v1/verify/url", json={"url": "http://192.168.0.10/"})
    assert res_priv.status_code == 400


def test_html_extractor_strips_scripts_and_preserves_educational_text() -> None:
    html = """
    <html>
      <head><title>Stack Data Structure</title><style>.x{color:red}</style></head>
      <body>
        <nav>Menu Home Login</nav>
        <script>alert('xss')</script>
        <main>
          <h1>Stacks</h1>
          <p>A stack operates on a Last-In-First-Out (LIFO) order.</p>
          <p>A queue operates on a Last-In-First-Out (LIFO) order.</p>
        </main>
        <footer>Copyright 2026</footer>
      </body>
    </html>
    """
    title, text = extract_readable_text_from_html(html)
    assert title == "Stack Data Structure"
    assert "alert" not in text
    assert "Menu Home" not in text
    assert "Last-In-First-Out (LIFO)" in text


def test_verify_url_endpoint_with_mocked_public_fetch(monkeypatch: pytest.MonkeyPatch) -> None:
    import backend.services.url_verification_service as uvs

    # Mock DNS resolution to a public IP (93.184.216.34)
    monkeypatch.setattr(
        uvs.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(2, 1, 6, "", ("93.184.216.34", port))],
    )

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url: str) -> httpx.Response:
            return httpx.Response(
                status_code=200,
                headers={"content-type": "text/html; charset=utf-8"},
                text=(
                    "<html><head><title>CS Notes</title></head><body>"
                    "<p>A stack operates on a Last-In-First-Out (LIFO) order.</p>"
                    "</body></html>"
                ),
            )

    monkeypatch.setattr(uvs.httpx, "Client", _FakeClient)

    client = TestClient(app)
    res = client.post(
        "/api/v1/verify/url",
        json={"url": "https://example.edu/cs/stacks.html", "source_context": "Data Structures"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["fetched_url"] == "https://example.edu/cs/stacks.html"
    assert body["page_title"] == "CS Notes"
    assert body["verdict"] == "trustworthy"
    assert body["claim_details"][0]["label"] == "SUPPORTED"
    assert body["claim_details"][0]["location"] == "https://example.edu/cs/stacks.html"


def test_verify_url_blocks_redirect_to_localhost(monkeypatch: pytest.MonkeyPatch) -> None:
    import backend.services.url_verification_service as uvs

    monkeypatch.setattr(
        uvs.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(2, 1, 6, "", ("93.184.216.34", port))],
    )

    class _RedirectClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def get(self, url: str) -> httpx.Response:
            return httpx.Response(
                status_code=302,
                headers={"location": "http://127.0.0.1:8000/internal"},
            )

    monkeypatch.setattr(uvs.httpx, "Client", _RedirectClient)

    client = TestClient(app)
    res = client.post("/api/v1/verify/url", json={"url": "https://example.edu/redirect"})
    assert res.status_code == 400
    assert "blocked" in res.json()["detail"].lower()
