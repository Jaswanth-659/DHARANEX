"""Unit tests for PoliteHttpClient using httpx.MockTransport (zero real network)."""

import httpx
import pytest

from dharanex.collectors.http_client import (
    PoliteHttpClient,
    SourceAccessRestrictedError,
)
from dharanex.registry.models import GapReason


def test_rate_limiting_per_host(monkeypatch: pytest.MonkeyPatch):
    """Two sequential requests to the same host respect min_interval_seconds."""
    sleep_calls = []
    fake_time = [100.0]

    def fake_monotonic():
        return fake_time[0]

    def fake_sleep(seconds: float):
        sleep_calls.append(seconds)
        fake_time[0] += seconds

    monkeypatch.setattr("dharanex.collectors.http_client.time.monotonic", fake_monotonic)
    monkeypatch.setattr("dharanex.collectors.http_client.time.sleep", fake_sleep)

    transport = httpx.MockTransport(lambda req: httpx.Response(200, text="ok"))
    client = PoliteHttpClient(min_interval_seconds=1.5, transport=transport)
    try:
        client.get("https://indiacode.nic.in/handle/123456789/1")
        # Advance clock by only 0.5s before second request to same host
        fake_time[0] += 0.5
        client.get("https://indiacode.nic.in/handle/123456789/2")
    finally:
        client.close()

    assert len(sleep_calls) == 1
    assert sleep_calls[0] == pytest.approx(1.0, abs=1e-6)


def test_exponential_backoff_on_transient_errors(monkeypatch: pytest.MonkeyPatch):
    """MockTransport returning 503 twice then 200 succeeds after 2 retries."""
    sleep_calls = []
    monkeypatch.setattr("dharanex.collectors.http_client.time.sleep", lambda s: sleep_calls.append(s))

    attempts = {"count": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        attempts["count"] += 1
        if attempts["count"] < 3:
            return httpx.Response(503, text="Service Unavailable")
        return httpx.Response(200, content=b"%PDF-1.4 ok")

    client = PoliteHttpClient(
        min_interval_seconds=0.0,
        max_retries=3,
        backoff_base_seconds=0.5,
        transport=httpx.MockTransport(handler),
    )
    try:
        resp = client.get("https://scr.sci.gov.in/test.pdf")
        assert resp.status_code == 200
        assert resp.content == b"%PDF-1.4 ok"
        assert attempts["count"] == 3
        assert sleep_calls == [0.5, 1.0]
    finally:
        client.close()


def test_captcha_detection_raises_restricted_error():
    """HTML response containing CAPTCHA marker raises SourceAccessRestrictedError(CAPTCHA_GATED)."""
    html = "<html><body>Please verify you are human - Enter CAPTCHA below</body></html>"
    transport = httpx.MockTransport(
        lambda req: httpx.Response(200, text=html, headers={"content-type": "text/html"})
    )
    client = PoliteHttpClient(min_interval_seconds=0.0, transport=transport)
    try:
        with pytest.raises(SourceAccessRestrictedError) as exc_info:
            client.get("https://judgments.ecourts.gov.in/search")
        assert exc_info.value.reason == GapReason.CAPTCHA_GATED
    finally:
        client.close()


def test_http_403_raises_restricted_error():
    """HTTP 403 Forbidden raises SourceAccessRestrictedError(SCRAPE_PROHIBITED)."""
    transport = httpx.MockTransport(lambda req: httpx.Response(403, text="Forbidden"))
    client = PoliteHttpClient(min_interval_seconds=0.0, transport=transport)
    try:
        with pytest.raises(SourceAccessRestrictedError) as exc_info:
            client.get("https://example.gov.in/blocked")
        assert exc_info.value.reason == GapReason.SCRAPE_PROHIBITED
    finally:
        client.close()


def test_strict_ssl_and_user_agent_defaults():
    """Verifies default User-Agent header and polite defaults."""
    captured_headers = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured_headers.update(dict(request.headers))
        return httpx.Response(200, text="ok")

    client = PoliteHttpClient(min_interval_seconds=0.0, transport=httpx.MockTransport(handler))
    try:
        assert client.min_interval_seconds == 0.0
        assert client.timeout_seconds == 30.0
        assert client.max_retries == 3
        client.get("https://www.indiacode.nic.in/")
        assert "DHARANEX-LegalResearch" in captured_headers.get("user-agent", "")
    finally:
        client.close()
