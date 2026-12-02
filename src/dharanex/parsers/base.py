"""DHARANEX Extensible Offline Parser Base Interface.

Operates strictly offline on raw vault bytes per ADAPT-01 and AIR-01.
Must never import networking libraries.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict

from pydantic import BaseModel, ConfigDict, Field


class ParsedDocumentStub(BaseModel):
    """Minimal structured output returned by BaseParser implementations."""

    model_config = ConfigDict(frozen=True)

    raw_text_preview: str
    char_count: int
    metadata: Dict[str, Any] = Field(default_factory=dict)


class BaseParser(ABC):
    """Abstract base class for strictly offline legal document parsers."""

    @abstractmethod
    def can_parse(self, mime_type: str, doc_type: str) -> bool:
        """Return True if this parser handles the given MIME type and document type."""

    @abstractmethod
    def parse(self, content: bytes, metadata: Dict[str, Any]) -> ParsedDocumentStub:
        """Extract structured representation from raw document bytes offline."""
