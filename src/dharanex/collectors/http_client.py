"""DHARANEX Polite HTTPX Acquisition Client.

Strictly isolated inside dharanex.collectors per D-08 and AIR-01.
Enforces per-host rate limiting, exponential backoff, strict SSL verification,
honest User-Agent identification, and explicit detection of CAPTCHA / 403 gates
without attempting to bypass them.
"""

from __future__ import annotations

import time
from typing import Dict, Optional
from urllib.parse import urlparse

import httpx

from dharanex.registry.models import GapReason


DEFAULT_USER_AGENT = "DHARANEX-LegalResearch/0.1 (+local-first-legal-intelligence)"
_RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}
_CAPTCHA_MARKERS = (
    "captcha",
    "verify you are human",
    "cf-turnstile",
    "g-recaptcha",
    "hcaptcha",
)


class SourceAccessRestrictedError(RuntimeError):
    """Raised when a legal portal blocks automated acquisition (CAPTCHA, 403, rate limit)."""

    def __init__(self, reason: GapReason, url: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason
        self.url = url


class PoliteHttpClient:
    """Polite HTTP/2-capable client with per-host rate limiting and exponential backoff."""

    def __init__(
        self,
        min_interval_seconds: float = 1.5,
        max_retries: int = 3,
        backoff_base_seconds: float = 1.0,
        timeout_seconds: float = 30.0,
        user_agent: str = DEFAULT_USER_AGENT,
        verify_ssl: bool = True,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self.min_interval_seconds = min_interval_seconds
        self.max_retries = max_retries
        self.backoff_base_seconds = backoff_base_seconds
        self.timeout_seconds = timeout_seconds
        self.user_agent = user_agent
        self._last_request_by_host: Dict[str, float] = {}

        self._client = httpx.Client(
            timeout=timeout_seconds,
            verify=verify_ssl,
            follow_redirects=True,
            headers={"User-Agent": user_agent},
            transport=transport,
        )

    def _wait_for_rate_limit(self, url: str) -> None:
        if self.min_interval_seconds <= 0:
            return
        host = urlparse(url).netloc.lower()
        now = time.monotonic()
        last = self._last_request_by_host.get(host)
        if last is not None:
            elapsed = now - last
            if elapsed < self.min_interval_seconds:
                time.sleep(self.min_interval_seconds - elapsed)
        self._last_request_by_host[host] = time.monotonic()

    def _check_access_restrictions(self, response: httpx.Response, url: str) -> None:
        if response.status_code == 403:
            raise SourceAccessRestrictedError(
                reason=GapReason.SCRAPE_PROHIBITED,
                url=url,
                message=f"HTTP 403 Forbidden at {url}",
            )
        content_type = response.headers.get("content-type", "").lower()
        if "text/html" in content_type or "application/xhtml" in content_type:
            body_lower = response.text.lower()
            for marker in _CAPTCHA_MARKERS:
                if marker in body_lower:
                    raise SourceAccessRestrictedError(
                        reason=GapReason.CAPTCHA_GATED,
                        url=url,
                        message=f"CAPTCHA gate detected ('{marker}') at {url}",
                    )

    def get(self, url: str, params: Optional[dict] = None) -> httpx.Response:
        """Perform a polite GET request with per-host rate limiting and exponential backoff."""
        last_exc: Optional[Exception] = None

        for attempt in range(self.max_retries + 1):
            self._wait_for_rate_limit(url)
            try:
                response = self._client.get(url, params=params)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_exc = exc
                if attempt < self.max_retries:
                    time.sleep(self.backoff_base_seconds * (2**attempt))
                    continue
                raise SourceAccessRestrictedError(
                    reason=GapReason.PORTAL_UNSTABLE,
                    url=url,
                    message=f"Transport failure after {self.max_retries} retries at {url}: {exc}",
                ) from exc

            if response.status_code in _RETRYABLE_STATUS_CODES:
                if attempt < self.max_retries:
                    time.sleep(self.backoff_base_seconds * (2**attempt))
                    continue
                reason = (
                    GapReason.RATE_LIMITED
                    if response.status_code == 429
                    else GapReason.PORTAL_UNSTABLE
                )
                raise SourceAccessRestrictedError(
                    reason=reason,
                    url=url,
                    message=f"HTTP {response.status_code} after {self.max_retries} retries at {url}",
                )

            self._check_access_restrictions(response, url)
            response.raise_for_status()
            return response

        raise SourceAccessRestrictedError(
            reason=GapReason.PORTAL_UNSTABLE,
            url=url,
            message=f"Request failed at {url}: {last_exc}",
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "PoliteHttpClient":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()
