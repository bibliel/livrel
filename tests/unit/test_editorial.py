from __future__ import annotations

from pathlib import Path

import pytest

from livrel.ast import (
    ContentUnit,
    Document,
    Emphasis,
    Epigraph,
    LanguageSpan,
    LineBreak,
    Paragraph,
    Text,
    Verse,
)
from livrel.editorial.profiles.livrel_fr.rules.epigraphs import (
    FrenchEpigraphQuotation,
)
from livrel.editorial.registry import EditorialProfileError, get_profile
from livrel.html import render_stylesheet
from livrel.markdown import parse_markdown
from livrel.serialization import serialize_document


def _document_from_markdown(markdown: str, source_path: Path) -> Document:
    return Document(
        content=(
            ContentUnit(
                unit_type="chapter",
                source_path=source_path,
                heading=None,
                number=None,
                title=None,
                subtitle=None,
                children=parse_markdown(markdown, source_path),
            ),
        )
    )


def _epigraph(document: Document) -> Epigraph:
    epigraph = document.content[0].children[0]
    assert isinstance(epigraph, Epigraph)
    return epigraph


def test_resolves_livrel_fr_profile_and_identity_transform() -> None:
    profile = get_profile("livrel-fr")
    document = Document(content=())

    assert profile.name == "livrel-fr"
    assert profile.transform(document) is document
    assert FrenchEpigraphQuotation().transform(document) is document


def test_rejects_unknown_editorial_profile() -> None:
    with pytest.raises(EditorialProfileError, match="Unknown editorial profile"):
        get_profile("unknown")


def test_assembles_base_css_before_profile_css_outside_project_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)

    stylesheet = render_stylesheet(get_profile("livrel-fr"))

    assert stylesheet.index("Livrel — Shared HTML base styles") < stylesheet.index(
        "FR-PAR-001"
    )
    assert "main {" in stylesheet
    assert 'font-family: Georgia, "Times New Roman", serif;' in stylesheet
    assert stylesheet.count("@media print") == 4
    assert "width: min(40%, 40ch);" in stylesheet
    assert "font-size: .85em;" in stylesheet
    assert "font-variant-caps: small-caps;" in stylesheet
    assert (
        '.epigraph:has(.epigraph-translation)[lang]:not([lang|="fr"]) '
        ".epigraph-original" in stylesheet
    )
    assert ".epigraph-translation { font-style: normal; }" in stylesheet
    assert "::before" not in stylesheet
    assert "::after" not in stylesheet
    assert "@media (max-width: 40rem)" in stylesheet


def test_adds_one_pair_of_guillemets_without_mutating_canonical_ast(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "chapter.md"
    canonical = _document_from_markdown(
        """\
:::: {.epigraph lang="la"}
Original.

::: {.translation lang="fr"}
First *emphasized* line\\
with [Latin]{lang=la}.

Second paragraph.
:::
::::
""",
        source_path,
    )

    canonical_payload = serialize_document(canonical, tmp_path)
    editorial = FrenchEpigraphQuotation().transform(canonical)
    canonical_translation = _epigraph(canonical).translation
    transformed_translation = _epigraph(editorial).translation

    assert canonical_translation is not None
    assert transformed_translation is not None
    assert canonical_translation.children != transformed_translation.children
    assert isinstance(canonical_translation.children[0], Paragraph)
    assert isinstance(transformed_translation.children[0], Paragraph)
    assert isinstance(transformed_translation.children[0].children[0], Text)
    assert transformed_translation.children[0].children[0].value == "«\u00a0"
    assert transformed_translation.children[0].children[0].location == (
        transformed_translation.source_location
    )
    assert isinstance(transformed_translation.children[0].children[2], Emphasis)
    assert any(
        isinstance(node, LineBreak)
        for node in transformed_translation.children[0].children
    )
    assert any(
        isinstance(node, LanguageSpan)
        for node in transformed_translation.children[0].children
    )
    final_paragraph = transformed_translation.children[-1]
    assert isinstance(final_paragraph, Paragraph)
    assert isinstance(final_paragraph.children[-1], Text)
    assert final_paragraph.children[-1].value == "\u00a0»"
    assert (
        final_paragraph.children[-1].location == transformed_translation.source_location
    )
    assert canonical == _document_from_markdown(
        """\
:::: {.epigraph lang="la"}
Original.

::: {.translation lang="fr"}
First *emphasized* line\\
with [Latin]{lang=la}.

Second paragraph.
:::
::::
""",
        source_path,
    )
    assert serialize_document(canonical, tmp_path) == canonical_payload
    assert "«\u00a0" not in canonical_payload
    assert editorial == FrenchEpigraphQuotation().transform(canonical)


def test_adds_guillemets_to_translation_verse_boundaries(tmp_path: Path) -> None:
    document = _document_from_markdown(
        """\
:::: {.epigraph lang="la"}
Original.

::: {.translation lang="fr"}
:::: {.verse lang="fr"}
First line
Second line
::::
:::
::::
""",
        tmp_path / "chapter.md",
    )

    translation = _epigraph(FrenchEpigraphQuotation().transform(document)).translation

    assert translation is not None
    verse = translation.children[0]
    assert isinstance(verse, Verse)
    first_line = verse.stanzas[0].lines[0]
    final_line = verse.stanzas[-1].lines[-1]
    assert isinstance(first_line.children[0], Text)
    assert first_line.children[0].value == "«\u00a0"
    assert isinstance(final_line.children[-1], Text)
    assert final_line.children[-1].value == "\u00a0»"


def test_preserves_existing_guillemets_in_translation_source(tmp_path: Path) -> None:
    document = _document_from_markdown(
        """\
:::: {.epigraph}
Original.
::: {.translation lang="fr"}
« Existing quotation marks. »
:::
::::
""",
        tmp_path / "chapter.md",
    )

    translation = _epigraph(FrenchEpigraphQuotation().transform(document)).translation

    assert translation is not None
    paragraph = translation.children[0]
    assert isinstance(paragraph, Paragraph)
    assert paragraph.children[0] == Text("«\u00a0", translation.source_location)
    assert any(
        isinstance(node, Text) and "« Existing quotation marks. »" in node.value
        for node in paragraph.children
    )
    assert paragraph.children[-1] == Text("\u00a0»", translation.source_location)
