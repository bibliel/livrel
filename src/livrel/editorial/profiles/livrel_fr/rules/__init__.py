"""Rules enabled by the livrel-fr editorial profile."""

from livrel.editorial.profiles.livrel_fr.rules.epigraphs import (
    FrenchEpigraphLayout,
    FrenchEpigraphQuotation,
)
from livrel.editorial.profiles.livrel_fr.rules.paragraphs import FrenchParagraphIndent
from livrel.editorial.profiles.livrel_fr.rules.punctuation import (
    FrenchPunctuationSpacing,
)
from livrel.editorial.profiles.livrel_fr.rules.quotations import FrenchQuotationLayout
from livrel.editorial.profiles.livrel_fr.rules.semantic_blocks import (
    FrenchSemanticBlockLayout,
)
from livrel.editorial.profiles.livrel_fr.rules.separators import FrenchSeparatorLayout
from livrel.editorial.profiles.livrel_fr.rules.titles import FrenchTitleLayout
from livrel.editorial.profiles.livrel_fr.rules.verse import FrenchVerseLayout

__all__ = [
    "FrenchEpigraphLayout",
    "FrenchEpigraphQuotation",
    "FrenchParagraphIndent",
    "FrenchPunctuationSpacing",
    "FrenchQuotationLayout",
    "FrenchSemanticBlockLayout",
    "FrenchSeparatorLayout",
    "FrenchTitleLayout",
    "FrenchVerseLayout",
]
