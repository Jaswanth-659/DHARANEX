"""DHARANEX User-Assisted Browser Acquisition Helper.

Strictly isolated inside dharanex.collectors per AIR-01.
Launches a visible (headed) Playwright Chromium browser so a human operator
can solve genuine CAPTCHAs or interactive gates on official portals without
ever bypassing access controls. Automatically captures the resulting PDF
download, validates its PDF magic bytes and legal content, computes SHA-256,
and stages it atomically to the target path with provenance metadata.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
from typing import Callable, Optional
from pydantic import BaseModel, ConfigDict

from dharanex.vault.manager import compute_sha256


class AssistedAcquisitionResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    target_path: str
    source_url: str
    sha256: str
    file_size_bytes: int
    collection_method: str = "HUMAN_ASSISTED_BROWSER"
    license_type: str = "OGDL_INDIA"
    acquired_at: str


def validate_pdf_bytes(raw_bytes: bytes, required_keywords: tuple[str, ...] = ()) -> None:
    """Verify bytes are a valid non-empty PDF and match expected legal keywords if given."""
    if not raw_bytes.startswith(b"%PDF-"):
        raise ValueError("Downloaded file is not a valid PDF (missing %PDF- header)")
    if len(raw_bytes) < 1024:
        raise ValueError(f"Downloaded PDF is unexpectedly small ({len(raw_bytes)} bytes)")
    if required_keywords:
        from dharanex.parsers.pdf_judgment import PdfJudgmentExtractor

        text, _ = PdfJudgmentExtractor()._extract_digital_text(raw_bytes)
        low = text.lower()
        missing = [kw for kw in required_keywords if kw.lower() not in low]
        if missing:
            raise ValueError(
                f"Downloaded PDF failed legal content validation; missing keywords: {missing}"
            )


def save_validated_pdf_atomically(
    raw_bytes: bytes,
    target_path: Path,
    source_url: str,
    required_keywords: tuple[str, ...] = (),
) -> AssistedAcquisitionResult:
    """Validate PDF bytes, compute SHA-256, and write atomically to target_path."""
    validate_pdf_bytes(raw_bytes, required_keywords=required_keywords)
    sha = compute_sha256(raw_bytes)
    dst = Path(target_path).resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)

    tmp_file: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=dst.parent, prefix="tmp_fixture_", suffix=".pdf", delete=False
        ) as tf:
            tmp_file = Path(tf.name)
            tf.write(raw_bytes)
            tf.flush()
            os.fsync(tf.fileno())
        os.replace(tmp_file, dst)
        tmp_file = None
    finally:
        if tmp_file and tmp_file.exists():
            try:
                tmp_file.unlink()
            except OSError:
                pass

    return AssistedAcquisitionResult(
        target_path=str(dst),
        source_url=source_url,
        sha256=sha,
        file_size_bytes=len(raw_bytes),
        acquired_at=datetime.now(timezone.utc).isoformat(),
    )


def verify_visible_browser_launch(notify_fn: Callable[[str], None] = print) -> dict:
    """Independently test launching a visible (headed) Chromium browser and return diagnostics."""
    import psutil
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        exe_path = p.chromium.executable_path
        if not Path(exe_path).is_file():
            raise FileNotFoundError(
                f"Playwright Chromium executable missing at {exe_path}. "
                "Install it with: python -m playwright install chromium"
            )
        notify_fn(f"[Browser Check] Executable: {exe_path}")
        browser = p.chromium.launch(headless=False, args=["--start-maximized"])
        try:
            ctx = browser.new_context(no_viewport=True)
            page = ctx.new_page()
            page.set_content("<title>DHARANEX Visible Browser Check</title><h1>DHARANEX Browser Ready</h1>")
            page.bring_to_front()
            title = page.title()
            # Find matching chrome.exe process IDs
            pids = [
                proc.info["pid"]
                for proc in psutil.process_iter(["pid", "exe"])
                if proc.info.get("exe") and Path(proc.info["exe"]).resolve() == Path(exe_path).resolve()
            ]
            notify_fn(f"[Browser Check] Launch OK | Connected={browser.is_connected()} | PIDs={pids} | Title={title!r}")
            return {
                "executable_path": exe_path,
                "connected": browser.is_connected(),
                "pids": pids,
                "title": title,
            }
        finally:
            browser.close()


def acquire_pdf_via_assisted_browser(
    start_url: str,
    target_path: Path,
    prompt_label: str,
    required_keywords: tuple[str, ...] = (),
    timeout_ms: int = 300_000,
    notify_fn: Callable[[str], None] = print,
) -> AssistedAcquisitionResult:
    """Open a visible Chromium window at start_url and wait for a PDF download.

    If the portal presents a CAPTCHA or search form, the user solves it directly
    in the browser and clicks Download/PDF. Playwright captures the download stream
    automatically (including downloads/PDFs opened in new tabs), validates it,
    and saves it directly to target_path.
    """
    import psutil
    from playwright.sync_api import sync_playwright

    notify_fn(f"\n[DHARANEX Assisted Acquisition] Opening official source for: {prompt_label}")
    notify_fn(f"[Diagnostic] Target URL: {start_url}")

    captured_bytes: Optional[bytes] = None
    captured_url: str = start_url

    with sync_playwright() as p:
        exe_path = p.chromium.executable_path
        if not Path(exe_path).is_file():
            raise FileNotFoundError(
                f"Playwright Chromium executable missing at {exe_path}. "
                "Install it with: python -m playwright install chromium"
            )
        notify_fn(f"[Diagnostic] Browser executable: {exe_path}")

        browser = p.chromium.launch(headless=False, args=["--start-maximized"])
        pids = [
            proc.info["pid"]
            for proc in psutil.process_iter(["pid", "exe"])
            if proc.info.get("exe") and Path(proc.info["exe"]).resolve() == Path(exe_path).resolve()
        ]
        notify_fn(f"[Diagnostic] Browser launched | Connected={browser.is_connected()} | PIDs={pids}")

        context = browser.new_context(accept_downloads=True, no_viewport=True)
        page = context.new_page()

        def _on_response(resp):
            nonlocal captured_bytes, captured_url
            try:
                ct = resp.headers.get("content-type", "").lower()
                if "application/pdf" in ct and resp.status == 200:
                    body = resp.body()
                    if body.startswith(b"%PDF-") and len(body) > 1024:
                        notify_fn(f"[Diagnostic] Inline PDF response captured ({len(body)} bytes) from {resp.url}")
                        captured_bytes = body
                        captured_url = resp.url
            except Exception:
                pass

        def _on_download(download):
            nonlocal captured_bytes, captured_url
            try:
                notify_fn(f"[Diagnostic] Download event triggered: {download.suggested_filename} ({download.url})")
                dl_path = download.path()
                if dl_path:
                    body = Path(dl_path).read_bytes()
                    if body.startswith(b"%PDF-") and len(body) > 1024:
                        notify_fn(f"[Diagnostic] Downloaded PDF captured ({len(body)} bytes)")
                        captured_bytes = body
                        captured_url = download.url or start_url
            except Exception as exc:
                notify_fn(f"[Diagnostic] Download read warning: {exc}")

        def _attach_page_listeners(p_obj):
            p_obj.on("response", _on_response)
            p_obj.on("download", _on_download)

        context.on("page", _attach_page_listeners)
        _attach_page_listeners(page)

        try:
            page.bring_to_front()
            notify_fn(f"[Diagnostic] Navigating to {start_url} ...")
            resp = page.goto(start_url, wait_until="domcontentloaded", timeout=60_000)
            status = resp.status if resp else "unknown"
            notify_fn(f"[Diagnostic] Navigation complete | HTTP {status} | Title={page.title()!r}")
            notify_fn("If a CAPTCHA or search form appears, please solve it in Chromium and click the PDF download link.")

            elapsed = 0
            step = 500
            while elapsed < timeout_ms and captured_bytes is None:
                page.wait_for_timeout(step)
                elapsed += step
        finally:
            browser.close()

    if captured_bytes is None:
        raise RuntimeError(f"No PDF download captured from {start_url} within timeout")

    return save_validated_pdf_atomically(
        raw_bytes=captured_bytes,
        target_path=target_path,
        source_url=captured_url,
        required_keywords=required_keywords,
    )


def update_corpus_manifest(manifest_path: Path, key: str, result: AssistedAcquisitionResult) -> None:
    """Record SHA-256 and provenance for an acquired fixture in corpus_manifest.json."""
    existing = {}
    if manifest_path.is_file():
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
    existing[key] = result.model_dump()
    manifest_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
