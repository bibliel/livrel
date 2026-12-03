from __future__ import annotations

from pathlib import Path

from livrel.ast import (
    ContentUnit,
    Document,
    Emphasis,
    Epigraph,
    Heading,
    Paragraph,
    Section,
    SourceLocation,
    Text,
)
from livrel.inspector import inspect_document


def test_displays_nested_nodes_and_truncates_text(tmp_path: Path) -> None:
    location = SourceLocation(file=tmp_path / "chapter.md", line=4)
    long_text = "A" * 70
    document = Document(
        content=(
            ContentUnit(
                unit_type="chapter",
                source_path=tmp_path / "chapter.md",
                heading=Heading(1, (Text("Title", location),), location),
                number=1,
                title="Title",
                subtitle=(Text("A subtitle", location),),
                children=(
                    Section(
                        heading=Heading(2, (Text("Section", location),), location),
                        children=(
                            Paragraph(
                                (Emphasis((Text(long_text, location),), location),),
                                location,
                            ),
                        ),
                    ),
                ),
            ),
        )
    )

    output = inspect_document(document)

    assert "ContentUnit (type='chapter', number=1, title='Title')" in output
    assert "Subtitle [line 4]" in output
    assert "Section" in output
    assert "Emphasis [line 4]" in output
    assert "A" * 57 + "..." in output
    assert "A" * 70 not in output


def test_details_show_complete_text_and_source_location(tmp_path: Path) -> None:
    location = SourceLocation(file=tmp_path / "chapter.md", line=2, column=3)
    document = Document(
        content=(
            ContentUnit(
                unit_type="preface",
                source_path=tmp_path / "chapter.md",
                heading=None,
                number=None,
                title=None,
                subtitle=None,
                children=(Paragraph((Text("Complete text", location),), location),),
            ),
        )
    )

    output = inspect_document(document, details=True)

    assert "Complete text" in output
    assert f"{location.file}:2:3" in output


def test_displays_an_empty_document() -> None:
    assert inspect_document(Document(content=())) == "Document"


def test_hides_whitespace_text_except_in_details(tmp_path: Path) -> None:
    location = SourceLocation(file=tmp_path / "chapter.md", line=1)
    document = Document(
        content=(
            ContentUnit(
                unit_type="chapter",
                source_path=location.file,
                heading=None,
                number=None,
                title=None,
                subtitle=None,
                children=(
                    Paragraph(
                        (
                            Text("First", location),
                            Text(" ", location),
                            Text("Second", location),
                        ),
                        location,
                    ),
                ),
            ),
        )
    )

    assert "Text ' '" not in inspect_document(document)
    assert "Text ' '" in inspect_document(document, details=True)


def test_displays_epigraph_attributes_and_location(tmp_path: Path) -> None:
    location = SourceLocation(file=tmp_path / "chapter.md", line=3)
    document = Document(
        content=(
            ContentUnit(
                unit_type="chapter",
                source_path=location.file,
                heading=None,
                number=None,
                title=None,
                subtitle=None,
                children=(
                    Epigraph(
                        children=(
                            Paragraph((Text("Quoted text", location),), location),
                        ),
                        language="grc",
                        attribution=None,
                        source_location=location,
                    ),
                ),
            ),
        )
    )

    output = inspect_document(document)

    assert "Epigraph (lang='grc') [line 3]" in output
    assert "Quoted text" in output
