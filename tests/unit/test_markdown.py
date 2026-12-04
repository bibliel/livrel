from __future__ import annotations

from pathlib import Path

import pytest

from livrel.ast import (
    BulletList,
    Emphasis,
    Epigraph,
    EpigraphTranslation,
    Heading,
    Line,
    LineBreak,
    Link,
    OrderedList,
    Paragraph,
    Quotation,
    Section,
    SemanticBlock,
    Strong,
    Text,
    ThematicBreak,
    Verse,
)
from livrel.document import _build_content_unit
from livrel.markdown import (
    MarkdownConfigurationError,
    MarkdownValidationError,
    parse_markdown,
    read_markdown,
)


def test_basic_markdown_matches_golden_ast(tmp_path: Path) -> None:
    source_path = tmp_path / "chapter.md"

    blocks = parse_markdown("# Title\n\nA paragraph.", source_path)
    heading = blocks[0]
    paragraph = blocks[1]
    assert isinstance(heading, Heading)
    assert isinstance(paragraph, Paragraph)

    assert blocks == (
        Heading(
            level=1,
            children=(Text(value="Title", location=heading.location),),
            location=heading.location,
        ),
        Paragraph(
            children=(Text(value="A paragraph.", location=paragraph.location),),
            location=paragraph.location,
        ),
    )


def test_parses_supported_nodes_and_source_locations(tmp_path: Path) -> None:
    source_path = tmp_path / "chapter.md"
    blocks = parse_markdown(
        """\
# Chapter III — A Strange Encounter

Paragraph with *emphasis*, **strength**, and [a link](https://example.test).

---

> A quotation.

- First item
  - Nested item

3. Third item
""",
        source_path,
    )

    heading, paragraph, thematic_break, quotation, bullet_list, ordered_list = blocks
    assert isinstance(heading, Heading)
    assert heading.location.line == 1
    assert isinstance(paragraph, Paragraph)
    assert paragraph.location.line == 3
    assert isinstance(paragraph.children[1], Emphasis)
    assert isinstance(paragraph.children[3], Strong)
    assert isinstance(paragraph.children[5], Link)
    assert isinstance(thematic_break, ThematicBreak)
    assert isinstance(quotation, Quotation)
    assert isinstance(bullet_list, BulletList)
    assert isinstance(bullet_list.items[0].children[1], BulletList)
    assert isinstance(ordered_list, OrderedList)
    assert ordered_list.start == 3


def test_builds_sections_and_extracts_title_number_and_subtitle(tmp_path: Path) -> None:
    source_path = tmp_path / "chapter.md"
    blocks = parse_markdown(
        """\
# Chapitre IV — Le départ

*Sous-titre*

## First section

Text.

### Nested section

More text.
""",
        source_path,
    )

    unit = _build_content_unit("chapter", source_path, blocks)

    assert unit.number == 4
    assert unit.title == "Le départ"
    assert unit.subtitle is not None
    assert unit.subtitle == (
        Text(value="Sous-titre", location=unit.subtitle[0].location),
    )
    assert unit.subtitle[0].location.line == 3

    first_section = unit.children[0]
    assert isinstance(first_section, Section)
    assert first_section.heading.level == 2

    nested_section = first_section.children[1]
    assert isinstance(nested_section, Section)
    assert nested_section.heading.level == 3


def test_removes_only_a_recognized_subtitle_paragraph(tmp_path: Path) -> None:
    source_path = tmp_path / "chapter.md"
    blocks = parse_markdown(
        """\
# Title

*Subtitle*

Paragraph.

*An ordinary italic paragraph.*
""",
        source_path,
    )

    unit = _build_content_unit("chapter", source_path, blocks)

    assert unit.subtitle is not None
    assert len(unit.children) == 2
    assert all(isinstance(child, Paragraph) for child in unit.children)


def test_does_not_extract_non_immediate_italic_paragraph_as_subtitle(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "chapter.md"
    blocks = parse_markdown(
        """\
# Title

Paragraph.

*An ordinary italic paragraph.*
""",
        source_path,
    )

    unit = _build_content_unit("chapter", source_path, blocks)

    assert unit.subtitle is None
    assert len(unit.children) == 2


def test_h1_is_optional_and_ambiguous_titles_are_preserved(tmp_path: Path) -> None:
    source_path = tmp_path / "preface.md"
    blocks = parse_markdown("A paragraph.", source_path)
    unit = _build_content_unit("preface", source_path, blocks)

    assert unit.heading is None
    assert unit.title is None
    assert unit.number is None

    ambiguous = parse_markdown("# Chapter surprise", source_path)
    ambiguous_unit = _build_content_unit("chapter", source_path, ambiguous)
    assert ambiguous_unit.number is None
    assert ambiguous_unit.title == "Chapter surprise"


def test_soft_breaks_escapes_and_comments_are_handled(tmp_path: Path) -> None:
    source_path = tmp_path / "chapter.md"
    blocks = parse_markdown(
        "First line\nsecond \\*literal\\* line.\n\n<!-- hidden -->\n\nVisible.",
        source_path,
    )

    assert len(blocks) == 2
    first = blocks[0]
    assert isinstance(first, Paragraph)
    assert (
        "".join(child.value for child in first.children if isinstance(child, Text))
        == "First line second *literal* line."
    )


def test_parses_epigraph_attributes_multiline_text_and_emphasis(tmp_path: Path) -> None:
    source_path = tmp_path / "chapter.md"
    blocks = parse_markdown(
        """\
# Title

::: {.epigraph lang="grc" author="Lucien" source="Philopseudès" location="12"}
Ἴλεως, *ἦν* δ’ἐγὼ, ἔστω ὁ ἀνδριὰς,
καὶ ἤπιος, οὕτως ἀνδρεῖος ὤν.
:::

Paragraph.
""",
        source_path,
    )

    epigraph = blocks[1]
    assert isinstance(epigraph, Epigraph)
    assert epigraph.language == "grc"
    assert epigraph.attribution is not None
    assert epigraph.attribution.author == "Lucien"
    assert epigraph.attribution.source == "Philopseudès"
    assert epigraph.attribution.location == "12"
    assert epigraph.source_location.line == 3
    assert isinstance(epigraph.children[0], Paragraph)
    assert isinstance(epigraph.children[0].children[1], Emphasis)


def test_parses_epigraphs_in_sections_without_affecting_blockquotes(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "chapter.md"
    blocks = parse_markdown(
        """\
# Title

## Section

::: {.epigraph}
First epigraph.
:::

> An ordinary quotation.

::: {.epigraph}
Second epigraph.
:::
""",
        source_path,
    )

    unit = _build_content_unit("chapter", source_path, blocks)
    section = unit.children[0]
    assert isinstance(section, Section)
    assert sum(isinstance(child, Epigraph) for child in section.children) == 2
    assert isinstance(section.children[1], Quotation)


def test_parses_nested_epigraph_translation_with_hard_breaks_and_locations(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "chapter.md"
    blocks = parse_markdown(
        """\
:::: {.epigraph lang="la" author="Quintilien"}
Multa magis quam multorum\\
lectione formenda mens.

::: {.translation lang="fr"}
C'est en *lisant* beaucoup\\
qu'il convient de former son esprit.
:::

::::
""",
        source_path,
    )

    epigraph = blocks[0]
    assert isinstance(epigraph, Epigraph)
    assert len(epigraph.children) == 1
    assert isinstance(epigraph.children[0], Paragraph)
    assert isinstance(epigraph.children[0].children[1], LineBreak)
    assert isinstance(epigraph.translation, EpigraphTranslation)
    assert epigraph.translation.language == "fr"
    assert len(epigraph.translation.children) == 1
    translation = epigraph.translation.children[0]
    assert isinstance(translation, Paragraph)
    assert isinstance(translation.children[1], Emphasis)
    assert isinstance(translation.children[3], LineBreak)
    assert epigraph.source_location.line == 1
    assert epigraph.translation.source_location.line == 5


def test_parses_epigraph_translation_multiple_paragraphs_and_verse(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "chapter.md"
    blocks = parse_markdown(
        """\
:::: {.epigraph}
Original first paragraph.

Original second paragraph.

::: {.translation lang="fr"}
Translation first paragraph.

Translation second paragraph.

:::: {.verse lang="fr"}
Premier vers
Second vers
::::
:::
::::
""",
        source_path,
    )

    epigraph = blocks[0]
    assert isinstance(epigraph, Epigraph)
    assert len(epigraph.children) == 2
    assert epigraph.translation is not None
    assert len(epigraph.translation.children) == 3
    assert isinstance(epigraph.translation.children[2], Verse)


@pytest.mark.parametrize(
    "markdown",
    [
        '::: {.epigraph unknown="value"}\nText.\n:::',
        '::: {.epigraph lang="not_a_tag!"}\nText.\n:::',
        "::: {.epigraph}\n:::",
        "::: {.epigraph}\nText.",
        "::: {.epigraph}\n::: {.epigraph}\nText.\n:::\n:::",
    ],
)
def test_rejects_invalid_epigraph_directives(markdown: str, tmp_path: Path) -> None:
    with pytest.raises(MarkdownValidationError, match="epigraph"):
        parse_markdown(markdown, tmp_path / "chapter.md")


@pytest.mark.parametrize(
    ("markdown", "message"),
    [
        ('::: {.translation lang="fr"}\nText.\n:::', "only supported"),
        (
            ":::: {.epigraph}\nOriginal.\n::: {.translation}\nTranslated.\n:::\n::::",
            "require a lang",
        ),
        (
            ":::: {.epigraph}\nOriginal.\n"
            '::: {.translation lang="invalid!"}\nTranslated.\n:::\n::::',
            "invalid BCP",
        ),
        (
            ':::: {.epigraph}\nOriginal.\n::: {.translation lang="fr"}\n:::\n::::',
            "cannot be empty",
        ),
        (
            ":::: {.epigraph}\nOriginal.\n"
            '::: {.translation lang="fr"}\nOne.\n:::\n'
            '::: {.translation lang="en"}\nTwo.\n:::\n::::',
            "multiple translations",
        ),
        (
            ":::: {.epigraph}\nOriginal.\n"
            '::: {.translation lang="fr"}\nTranslation.\n:::\n'
            "More original.\n::::",
            "cannot follow",
        ),
    ],
)
def test_rejects_invalid_epigraph_translation_directives(
    markdown: str, message: str, tmp_path: Path
) -> None:
    with pytest.raises(MarkdownValidationError, match=message):
        parse_markdown(markdown, tmp_path / "chapter.md")


def test_reports_missing_and_invalid_utf8_sources(tmp_path: Path) -> None:
    missing_path = tmp_path / "missing.md"
    invalid_path = tmp_path / "invalid.md"
    invalid_path.write_bytes(b"\xff")

    with pytest.raises(MarkdownConfigurationError, match="not found"):
        read_markdown(missing_path)
    with pytest.raises(MarkdownConfigurationError, match="UTF-8"):
        read_markdown(invalid_path)


def test_parses_semantic_blocks_and_preserves_lines(tmp_path: Path) -> None:
    source_path = tmp_path / "chapter.md"
    blocks = parse_markdown(
        '::: {.block kind="inscription" lang="la" preserve-lines}\n'
        "VENERI *TVRBVL*\nEVTYCHES MYRO\n:::\n",
        source_path,
    )

    block = blocks[0]
    assert isinstance(block, SemanticBlock)
    assert block.kind == "inscription"
    assert block.language == "la"
    assert block.preserve_lines
    first_line = block.children[0]
    second_line = block.children[1]
    assert isinstance(first_line, Line)
    assert isinstance(second_line, Line)
    assert [first_line.location.line, second_line.location.line] == [2, 3]
    assert isinstance(first_line.children[1], Emphasis)


@pytest.mark.parametrize(
    "markdown",
    [
        "<span>Raw HTML</span>",
        "# One\n\n# Two",
        "```python\nprint('unsupported')\n```",
        "![Image](cover.png)",
        "| Name |\n| --- |\n| Value |",
    ],
)
def test_rejects_unsupported_markdown(markdown: str, tmp_path: Path) -> None:
    with pytest.raises(MarkdownValidationError):
        parse_markdown(markdown, tmp_path / "chapter.md")
