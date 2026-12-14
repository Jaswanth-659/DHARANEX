"""DHARANEX Offline Tesseract OCR Fallback Engine.

Provides offline OCR extraction for scanned legal PDFs using Pillow,
pypdfium2 (for pure-library PDF page rendering without external Poppler),
and Tesseract OCR (`tesseract.exe`) per OCR-01 and D3-04.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any, List, Optional, Tuple

from PIL import Image, ImageOps
import pypdfium2 as pdfium


def _import_pytesseract() -> Any:
    """Import pytesseract, tolerating WDAC-blocked optional pandas DLLs on Windows."""
    try:
        import pytesseract as _pt  # type: ignore[import-untyped]
        return _pt
    except (ImportError, SystemError, AttributeError):
        # pytesseract only catches ModuleNotFoundError for optional pandas;
        # setting sys.modules["pandas"] = None turns a DLL-blocked pandas
        # import into ModuleNotFoundError without altering site-packages.
        stale = [k for k in sys.modules if k == "pandas" or k.startswith("pandas.")]
        saved = {k: sys.modules.pop(k) for k in stale}
        sys.modules["pandas"] = None  # type: ignore[assignment]
        try:
            import pytesseract as _pt  # type: ignore[import-untyped]
            return _pt
        finally:
            sys.modules.pop("pandas", None)
            sys.modules.update(saved)


pytesseract = _import_pytesseract()


_WINDOWS_TESSERACT_CANDIDATES = (
    Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe"),
    Path(r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe"),
)


def find_tesseract_executable() -> Optional[str]:
    """Locate tesseract executable on PATH or standard Windows installation directories."""
    on_path = shutil.which("tesseract")
    if on_path:
        return on_path
    for candidate in _WINDOWS_TESSERACT_CANDIDATES:
        if candidate.is_file():
            return str(candidate)
    return None


class TesseractOcrEngine:
    """Offline Tesseract OCR engine with Windows auto-detection and language routing."""

    def __init__(
        self,
        tesseract_cmd: Optional[str] = None,
        dpi_scale: float = 2.0,
    ) -> None:
        self.tesseract_cmd = tesseract_cmd or find_tesseract_executable()
        self.dpi_scale = dpi_scale
        if self.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = self.tesseract_cmd

    def get_available_languages(self) -> List[str]:
        """Query available tessdata languages from the local Tesseract binary."""
        if not self.tesseract_cmd:
            return []
        try:
            proc = subprocess.run(
                [self.tesseract_cmd, "--list-langs"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            lines = (proc.stdout + "\n" + proc.stderr).splitlines()
            langs: List[str] = []
            for ln in lines:
                s = ln.strip()
                if not s or s.lower().startswith("list of available languages"):
                    continue
                langs.append(s)
            return langs
        except Exception:
            return []

    def resolve_languages(
        self, requested: Optional[List[str]] = None
    ) -> Tuple[List[str], List[str]]:
        """Resolve requested OCR languages against installed tessdata packs.

        Returns (languages_to_use, warnings).
        """
        req = requested or ["eng"]
        available = set(self.get_available_languages())
        if not available:
            return ["eng"], ["Could not enumerate Tesseract languages; defaulting to 'eng'"]

        selected: List[str] = []
        warnings: List[str] = []
        for lang in req:
            if lang in available:
                selected.append(lang)
            else:
                warnings.append(
                    f"Requested OCR language pack '{lang}' not installed in local tessdata; skipping"
                )

        if not selected:
            fallback = "eng" if "eng" in available else next(iter(available))
            selected = [fallback]
            warnings.append(f"Falling back to available OCR language '{fallback}'")

        return selected, warnings

    @staticmethod
    def preprocess_image(image: Image.Image) -> Image.Image:
        """Lightweight grayscale + autocontrast preprocessing for scanned legal pages."""
        gray = ImageOps.grayscale(image)
        return ImageOps.autocontrast(gray)

    def extract_text_from_image(
        self,
        image: Image.Image,
        languages: Optional[List[str]] = None,
    ) -> Tuple[str, List[str], List[str]]:
        """Run offline Tesseract OCR on a single Pillow Image."""
        if not self.tesseract_cmd:
            return "", [], ["Tesseract OCR binary not found on system"]

        langs_to_use, warnings = self.resolve_languages(languages)
        lang_expr = "+".join(langs_to_use)
        processed = self.preprocess_image(image)
        text = pytesseract.image_to_string(processed, lang=lang_expr)
        return text, langs_to_use, warnings

    def extract_text_from_pdf(
        self,
        pdf_bytes: bytes,
        languages: Optional[List[str]] = None,
    ) -> Tuple[str, List[str], List[str]]:
        """Render PDF pages via pypdfium2 and run offline Tesseract OCR per page."""
        if not self.tesseract_cmd:
            return "", [], ["Tesseract OCR binary not found on system"]

        langs_to_use, warnings = self.resolve_languages(languages)
        lang_expr = "+".join(langs_to_use)
        page_texts: List[str] = []

        doc = pdfium.PdfDocument(pdf_bytes)
        try:
            for idx in range(len(doc)):
                page = doc[idx]
                bitmap = page.render(scale=self.dpi_scale)
                pil_img = bitmap.to_pil()
                processed = self.preprocess_image(pil_img)
                page_text = pytesseract.image_to_string(processed, lang=lang_expr)
                page_texts.append(page_text)
        finally:
            doc.close()

        return "\n".join(page_texts), langs_to_use, warnings
