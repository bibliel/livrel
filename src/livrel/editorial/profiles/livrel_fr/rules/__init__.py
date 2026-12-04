"""Rules enabled by the livrel-fr editorial profile."""

from livrel.editorial.profiles.livrel_fr.rules.epigraphs import (
    FrenchEpigraphLayout,
    FrenchEpigraphQuotation,
)
from livrel.editorial.profiles.livrel_fr.rules.paragraphs import FrenchParagraphIndent
from livrel.editorial.profiles.livrel_fr.rules.punctuation import (
    FrenchPunctuationSpacing,
)

__all__ = [
    "FrenchEpigraphLayout",
    "FrenchEpigraphQuotation",
    "FrenchParagraphIndent",
    "FrenchPunctuationSpacing",
]
