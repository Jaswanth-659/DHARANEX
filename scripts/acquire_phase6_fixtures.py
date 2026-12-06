"""Acquire authentic Phase 6 acceptance fixtures via user-assisted browser workflow.

Usage (from repo root):
  python scripts/acquire_phase6_fixtures.py
"""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dharanex.collectors.assisted_browser import (  # noqa: E402
    acquire_pdf_via_assisted_browser,
    update_corpus_manifest,
    verify_visible_browser_launch,
)

CORPUS_DIR = ROOT / "tests" / "fixtures" / "legal_corpus"
MANIFEST_PATH = CORPUS_DIR / "corpus_manifest.json"


def main() -> int:
    # Step 0: Verify visible Chromium launch independently before portal navigation
    verify_visible_browser_launch()
    if "--check-browser" in sys.argv:
        return 0

    CORPUS_DIR.mkdir(parents=True, exist_ok=True)

    sci_target = CORPUS_DIR / "sci_judgment.pdf"
    if not sci_target.is_file():
        sci_res = acquire_pdf_via_assisted_browser(
            start_url="https://scr.sci.gov.in/",
            target_path=sci_target,
            prompt_label="Supreme Court Judgment (SLICE-01)",
            required_keywords=("supreme court",),
        )
        update_corpus_manifest(MANIFEST_PATH, "sci_judgment", sci_res)
        print(f"[OK] Saved {sci_target} (SHA-256: {sci_res.sha256})")
    else:
        print(f"[SKIP] {sci_target} already exists")

    act_target = CORPUS_DIR / "A1996-26.pdf"
    if not act_target.is_file():
        act_res = acquire_pdf_via_assisted_browser(
            start_url="https://www.indiacode.nic.in/handle/123456789/1978",
            target_path=act_target,
            prompt_label="Arbitration and Conciliation Act, 1996 (SLICE-02)",
            required_keywords=("arbitration", "1996"),
        )
        update_corpus_manifest(MANIFEST_PATH, "arbitration_act_1996", act_res)
        print(f"[OK] Saved {act_target} (SHA-256: {act_res.sha256})")
    else:
        print(f"[SKIP] {act_target} already exists")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
