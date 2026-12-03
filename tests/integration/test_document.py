from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from livrel.cli import app
from livrel.document import build_document
from livrel.project import discover_project
from livrel.serialization import deserialize_document, serialize_document
from livrel.validation import validate_project

runner = CliRunner()


def test_assembles_manifest_files_in_order_without_mutating_sources(
    project_directory: Path,
) -> None:
    manifest_path = project_directory / "edition.yaml"
    manifest_path.write_text(
        """\
work: {title: Title, author: Author, language: en}
edition: {}
content:
  - type: preface
    path: text/preface.md
  - type: chapter
    path: text/chapter.md
""",
        encoding="utf-8",
    )
    text_directory = project_directory / "text"
    text_directory.mkdir(exist_ok=True)
    preface_path = text_directory / "preface.md"
    chapter_path = text_directory / "chapter.md"
    preface_path.write_text("# Preface\n\nOpening.", encoding="utf-8")
    chapter_path.write_text("# Chapter 1\n\nBeginning.", encoding="utf-8")
    original_chapter = chapter_path.read_text(encoding="utf-8")

    document = build_document(discover_project(project_directory))

    assert [unit.unit_type for unit in document.content] == ["preface", "chapter"]
    assert document.content[1].number == 1
    assert chapter_path.read_text(encoding="utf-8") == original_chapter


def test_assembles_a_complete_work_content_unit(project_directory: Path) -> None:
    manifest_path = project_directory / "edition.yaml"
    manifest_path.write_text(
        """\
work: {title: La Vénus d'Ille, author: Prosper Mérimée, language: fr}
edition: {}
content:
  - type: work
    path: text/work.md
""",
        encoding="utf-8",
    )
    source_path = project_directory / "text" / "work.md"
    source_path.write_text("# La Vénus d'Ille\n\nA complete work.", encoding="utf-8")

    document = build_document(discover_project(project_directory))

    assert document.content[0].unit_type == "work"
    assert document.content[0].number is None
    assert document.content[0].title == "La Vénus d'Ille"


def test_build_ast_writes_a_round_trippable_generated_document(
    project_directory: Path,
) -> None:
    source_path = project_directory / "text" / "chapter-01.md"
    source_path.parent.mkdir(exist_ok=True)
    source_path.write_text("# Chapter I\n\nText.", encoding="utf-8")

    result = runner.invoke(
        app, ["--project", str(project_directory), "build", "--format", "ast"]
    )

    output_path = project_directory / "build" / "ast" / "document.json"
    assert result.exit_code == 0
    assert output_path.is_file()
    document = deserialize_document(
        output_path.read_text(encoding="utf-8"), project_directory
    )
    assert document.content[0].number == 1


def test_ast_show_reads_nested_generated_document(project_directory: Path) -> None:
    source_path = project_directory / "text" / "chapter-01.md"
    source_path.parent.mkdir(exist_ok=True)
    source_path.write_text(
        "# Chapter I\n\n*Subtitle*\n\n## A section\n\nText with *emphasis*.",
        encoding="utf-8",
    )
    document = build_document(discover_project(project_directory))
    output_path = project_directory / "build" / "ast" / "document.json"
    output_path.parent.mkdir(parents=True)
    output_path.write_text(
        serialize_document(document, project_directory), encoding="utf-8"
    )

    result = runner.invoke(
        app, ["--project", str(project_directory), "ast", "show", "--details"]
    )

    assert result.exit_code == 0
    assert "Section" in result.output
    assert "Emphasis" in result.output
    assert str(source_path) in result.output
    assert "Subtitle" in result.output
    assert result.output.count("Subtitle") == 2


def test_ast_show_reports_malformed_generated_document(project_directory: Path) -> None:
    output_path = project_directory / "build" / "ast" / "document.json"
    output_path.parent.mkdir(parents=True)
    output_path.write_text("{invalid json", encoding="utf-8")

    result = runner.invoke(app, ["--project", str(project_directory), "ast", "show"])

    assert result.exit_code == 2
    assert "Invalid AST JSON" in result.output


def test_venus_d_ille_fixture_has_no_validation_errors() -> None:
    project_directory = Path(__file__).parents[2] / "books" / "venus-d-ille"
    if not project_directory.is_dir():
        pytest.skip("The Venus d'Ille integration fixture is not available.")

    result = validate_project(discover_project(project_directory))

    assert result.error_count == 0
