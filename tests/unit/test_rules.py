from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from livrel.ast import (
    ContentUnit,
    Document,
    Emphasis,
    LanguageSpan,
    Paragraph,
    SourceLocation,
    Text,
)
from livrel.editorial.profile import EditorialProfile
from livrel.editorial.profiles.livrel_fr.rules.punctuation import (
    FrenchPunctuationSpacing,
    Spacing,
    punctuation_table,
)
from livrel.editorial.registry import get_profile
from livrel.editorial.rule import EditorialRule, RuleMetadata
from livrel.html import render_stylesheet


def _document(children: tuple[Text | Emphasis | LanguageSpan, ...]) -> Document:
    location = SourceLocation(Path("chapter.md"), 1)
    return Document(
        content=(
            ContentUnit(
                unit_type="chapter",
                source_path=location.file,
                heading=None,
                number=None,
                title=None,
                subtitle=None,
                children=(Paragraph(children, location),),
            ),
        )
    )


def _normalized(value: str) -> str:
    document = _document((Text(value, SourceLocation(Path("chapter.md"), 1)),))
    result = FrenchPunctuationSpacing().transform(document)
    paragraph = result.content[0].children[0]
    assert isinstance(paragraph, Paragraph)
    text = paragraph.children[0]
    assert isinstance(text, Text)
    return text.value


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Oui,non", "Oui, non"),
        ("Bonjour.Suivant", "Bonjour. Suivant"),
        ("Oui ;non", "Oui\u202f; non"),
        ("Oui!non", "Oui\u202f! non"),
        ("Oui?non", "Oui\u202f? non"),
        ("Attention :ici", "Attention\u00a0: ici"),
        ("a–b", "a – b"),
        ("«Bonjour»", "«\u00a0Bonjour\u00a0»"),
        ("Bonjour(oui)", "Bonjour (oui)"),
        ("Bonjour[oui]", "Bonjour [oui]"),
        ("(oui)ensuite", "(oui) ensuite"),
        ("[oui]ensuite", "[oui] ensuite"),
    ],
)
def test_normalizes_french_punctuation_table(source: str, expected: str) -> None:
    assert _normalized(source) == expected


def test_normalizes_multiple_spaces_and_is_idempotent() -> None:
    normalized = _normalized("Bonjour  !  Suite")

    assert normalized == "Bonjour\u202f! Suite"
    assert _normalized(normalized) == normalized
    assert _normalized("Fin !") == "Fin\u202f!"
    assert _normalized("! Début") == "! Début"


def test_preserves_decimals_abbreviations_and_urls() -> None:
    assert _normalized("La valeur est 3.14.") == "La valeur est 3.14."
    assert _normalized("M.  Dupont") == "M.  Dupont"
    assert _normalized("Voir https://example.test/a?x=1.") == (
        "Voir https://example.test/a?x=1."
    )


def test_normalizes_spacing_across_eligible_inline_boundaries() -> None:
    location = SourceLocation(Path("chapter.md"), 1)
    canonical = _document(
        (
            Text("Est-ce vraiment ", location),
            Emphasis((Text("possible", location),), location),
            Text(" ?", location),
        )
    )

    result = FrenchPunctuationSpacing().transform(canonical)
    paragraph = result.content[0].children[0]
    assert isinstance(paragraph, Paragraph)
    final = paragraph.children[-1]
    assert isinstance(final, Text)
    assert final.value == "\u202f?"
    assert canonical.content[0].children[0] == Paragraph(
        canonical.content[0].children[0].children, location
    )


def test_preserves_foreign_language_spans_and_source_locations() -> None:
    location = SourceLocation(Path("chapter.md"), 1)
    canonical = _document(
        (
            Text("Bonjour", location),
            LanguageSpan("en", (Text(" !", location),), location),
        )
    )

    result = FrenchPunctuationSpacing().transform(canonical)
    paragraph = result.content[0].children[0]
    assert isinstance(paragraph, Paragraph)
    foreign = paragraph.children[1]
    assert isinstance(foreign, LanguageSpan)
    assert foreign.children == (Text(" !", location),)
    assert foreign.location == location


@dataclass(frozen=True)
class _Rule(EditorialRule):
    metadata: RuleMetadata
    marker: str

    def transform(self, document: Document) -> Document:
        return document

    def css(self, target: str) -> str:
        return self.marker if target == "html" else ""


def test_profile_orders_rules_aggregates_css_and_exposes_catalogue() -> None:
    profile = EditorialProfile(
        name="test",
        rules=(
            _Rule(RuleMetadata("ONE", "One", "First"), "one"),
            _Rule(RuleMetadata("TWO", "Two", "Second"), "two"),
        ),
    )

    assert profile.stylesheet("html") == "one\n\ntwo\n"
    assert [item.id for item in profile.catalogue] == ["ONE", "TWO"]
    assert profile.transform(Document(content=())) == Document(content=())


def test_livrel_fr_catalogue_and_punctuation_table_are_stable() -> None:
    profile = get_profile("livrel-fr")

    assert [item.id for item in profile.catalogue] == [
        "FR-EPG-001",
        "FR-PUN-001",
        "FR-PAR-001",
        "FR-EPG-002",
        "FR-TIT-001",
        "FR-CIT-001",
        "FR-SEP-001",
        "FR-VER-001",
        "FR-BLK-001",
    ]
    assert punctuation_table()[":"] == (Spacing.NBSP, Spacing.WORD)
    assert punctuation_table()["!"] == (Spacing.NARROW_NBSP, Spacing.WORD)
    assert len({item.id for item in profile.catalogue}) == len(profile.catalogue)
    stylesheet = render_stylesheet(profile)
    assert "--reader-max-width: 76ch;" in stylesheet
    assert "width: min(100% - 2rem, var(--reader-max-width));" in stylesheet
    for rule in profile.catalogue:
        if rule.id != "FR-PUN-001" and rule.id != "FR-EPG-001":
            assert f"* {rule.id} —" in stylesheet
    root = Path(__file__).parents[2]
    profile_directory = root / "src" / "livrel" / "editorial" / "profiles" / "livrel_fr"
    assert not (profile_directory / "style.css").exists()
    assert not (profile_directory / "typography.py").exists()
