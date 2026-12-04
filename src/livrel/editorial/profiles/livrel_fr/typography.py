"""Backward-compatible access to the former epigraph typography transform."""

from __future__ import annotations

from livrel.ast import Document
from livrel.editorial.profiles.livrel_fr.rules.epigraphs import (
    FrenchEpigraphQuotation,
)


def transform(document: Document) -> Document:
    """Apply the epigraph quotation transformation."""
    return FrenchEpigraphQuotation().transform(document)
