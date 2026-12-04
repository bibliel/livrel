"""The built-in French-oriented Livrel editorial profile."""

from __future__ import annotations

from livrel.ast import Document
from livrel.editorial.profile import EditorialProfile
from livrel.editorial.profiles.livrel_fr.rules import (
    FrenchEpigraphLayout,
    FrenchEpigraphQuotation,
    FrenchParagraphIndent,
    FrenchPunctuationSpacing,
    FrenchQuotationLayout,
    FrenchSemanticBlockLayout,
    FrenchSeparatorLayout,
    FrenchTitleLayout,
    FrenchVerseLayout,
)

PROFILE = EditorialProfile(
    name="livrel-fr",
    rules=(
        FrenchEpigraphQuotation(),
        FrenchPunctuationSpacing(),
        FrenchParagraphIndent(),
        FrenchEpigraphLayout(),
        FrenchTitleLayout(),
        FrenchQuotationLayout(),
        FrenchSeparatorLayout(),
        FrenchVerseLayout(),
        FrenchSemanticBlockLayout(),
    ),
)


def transform(document: Document) -> Document:
    """Apply all livrel-fr rules in their declared order."""
    return PROFILE.transform(document)


__all__ = ["PROFILE", "transform"]
