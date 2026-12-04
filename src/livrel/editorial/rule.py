"""Format-independent editorial rule primitives."""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass
from typing import ClassVar

from livrel.ast import Document


@dataclass(frozen=True)
class RuleMetadata:
    """Stable descriptive metadata for an editorial rule."""

    id: str
    title: str
    description: str
    reference: str | None = None


class EditorialRule(ABC):
    """A pure document transformation with optional target-specific CSS."""

    metadata: ClassVar[RuleMetadata]

    def transform(self, document: Document) -> Document:
        """Return a transformed editorial document."""
        return document

    def css(self, target: str) -> str:
        """Return CSS for a rendering target, if applicable."""
        del target
        return ""
