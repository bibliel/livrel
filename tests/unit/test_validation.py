from __future__ import annotations

from pathlib import Path

from livrel.project import discover_project
from livrel.validation import validate_project


def _write_manifest(project_root: Path, paths: list[str]) -> None:
    content = "\n".join(f"  - type: chapter\n    path: {path}" for path in paths)
    (project_root / "edition.yaml").write_text(
        f"""\
work: {{title: Title, author: Author, language: en}}
edition: {{}}
content:
{content}
""",
        encoding="utf-8",
    )


def test_reports_manifest_validation_errors(tmp_path: Path) -> None:
    (tmp_path / "edition.yaml").write_text(
        "work: {}\nedition: {}\ncontent: []\n", encoding="utf-8"
    )

    result = validate_project(discover_project(tmp_path))

    assert [item.code for item in result.diagnostics] == ["MAN001"]
    assert result.diagnostics[0].severity == "error"


def test_reports_source_file_diagnostics(tmp_path: Path) -> None:
    _write_manifest(
        tmp_path,
        ["text/missing.md", "text/empty.md", "text/heading.md"],
    )
    text_directory = tmp_path / "text"
    text_directory.mkdir()
    (text_directory / "empty.md").write_text("", encoding="utf-8")
    (text_directory / "heading.md").write_text("# Heading\n", encoding="utf-8")
    (text_directory / "undeclared.md").write_text("Text.", encoding="utf-8")

    result = validate_project(discover_project(tmp_path))
    codes = {item.code for item in result.diagnostics}

    assert {"SRC001", "SRC002", "SRC003", "SRC004"} <= codes
    severities = {item.code: item.severity for item in result.diagnostics}
    assert severities["SRC001"] == "error"
    assert severities["SRC002"] == "error"
    assert severities["SRC003"] == "warning"
    assert severities["SRC004"] == "warning"


def test_reports_structure_comments_and_link_diagnostics(tmp_path: Path) -> None:
    _write_manifest(tmp_path, ["text/chapter.md", "text/multiple.md"])
    text_directory = tmp_path / "text"
    text_directory.mkdir()
    chapter_path = text_directory / "chapter.md"
    source = """\
# Main

### Skipped level

<!-- TODO: expand this section -->

[Missing file](missing.md)
[Missing anchor](#missing-anchor)
"""
    chapter_path.write_text(source, encoding="utf-8")
    (text_directory / "multiple.md").write_text("# One\n\n# Two\n", encoding="utf-8")

    result = validate_project(discover_project(tmp_path))
    codes = {item.code for item in result.diagnostics}

    assert {"STR001", "STR002", "STR003", "LNK001", "LNK002"} <= codes
    severities = {item.code: item.severity for item in result.diagnostics}
    assert severities["STR001"] == "error"
    assert severities["STR002"] == "warning"
    assert severities["STR003"] == "warning"
    assert severities["LNK001"] == "error"
    assert severities["LNK002"] == "error"
    assert chapter_path.read_text(encoding="utf-8") == source


def test_valid_lists_and_quotations_do_not_create_diagnostics(tmp_path: Path) -> None:
    _write_manifest(tmp_path, ["text/chapter.md"])
    text_directory = tmp_path / "text"
    text_directory.mkdir()
    (text_directory / "chapter.md").write_text(
        """\
# Title

> A quotation.

- Item
  - Nested item
""",
        encoding="utf-8",
    )

    result = validate_project(discover_project(tmp_path))

    assert result.valid
    assert result.diagnostics == ()


def test_maps_epigraph_parser_errors_to_diagnostics(tmp_path: Path) -> None:
    _write_manifest(
        tmp_path,
        ["text/invalid.md", "text/empty.md", "text/nested.md"],
    )
    text_directory = tmp_path / "text"
    text_directory.mkdir()
    (text_directory / "invalid.md").write_text(
        '::: {.epigraph unknown="value"}\nText.\n:::\n', encoding="utf-8"
    )
    (text_directory / "empty.md").write_text("::: {.epigraph}\n:::\n", encoding="utf-8")
    (text_directory / "nested.md").write_text(
        "::: {.epigraph}\n::: {.epigraph}\nText.\n:::\n:::\n",
        encoding="utf-8",
    )

    result = validate_project(discover_project(tmp_path))

    assert {item.code for item in result.diagnostics} == {"EPG001", "EPG002", "EPG003"}


def test_maps_translation_parser_errors_to_diagnostics(tmp_path: Path) -> None:
    _write_manifest(
        tmp_path,
        ["text/outside.md", "text/empty.md", "text/duplicate.md", "text/language.md"],
    )
    text_directory = tmp_path / "text"
    text_directory.mkdir()
    (text_directory / "outside.md").write_text(
        '::: {.translation lang="fr"}\nText.\n:::\n', encoding="utf-8"
    )
    (text_directory / "empty.md").write_text(
        ':::: {.epigraph}\nOriginal.\n::: {.translation lang="fr"}\n:::\n::::\n',
        encoding="utf-8",
    )
    (text_directory / "duplicate.md").write_text(
        ':::: {.epigraph}\nOriginal.\n::: {.translation lang="fr"}\nOne.\n:::\n'
        '::: {.translation lang="en"}\nTwo.\n:::\n::::\n',
        encoding="utf-8",
    )
    (text_directory / "language.md").write_text(
        ":::: {.epigraph}\nOriginal.\n::: {.translation}\nText.\n:::\n::::\n",
        encoding="utf-8",
    )

    result = validate_project(discover_project(tmp_path))

    assert {item.code for item in result.diagnostics} == {"TRN001", "TRN002", "TRN003"}
