from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from livrel import __version__
from livrel.cli import app

runner = CliRunner()


def test_help_and_version() -> None:
    help_result = runner.invoke(app, ["--help"])
    version_result = runner.invoke(app, ["--version"])

    assert help_result.exit_code == 0
    assert "Validate the project manifest" in help_result.output
    assert version_result.exit_code == 0
    assert version_result.output.strip() == __version__


def test_validate_exit_codes(project_directory: Path, tmp_path: Path) -> None:
    missing_directory = tmp_path / "missing-project"
    missing_directory.mkdir()
    valid_result = runner.invoke(app, ["--project", str(project_directory), "validate"])
    missing_result = runner.invoke(
        app, ["--project", str(missing_directory), "validate"]
    )

    assert valid_result.exit_code == 0
    assert "Manifest is valid" in valid_result.output
    assert missing_result.exit_code == 2
    assert "Could not find edition.yaml" in missing_result.output


def test_validation_failure_has_exit_code_one(project_directory: Path) -> None:
    (project_directory / "edition.yaml").write_text(
        "work: {}\nedition: {}\ncontent: []\n", encoding="utf-8"
    )

    result = runner.invoke(app, ["--project", str(project_directory), "validate"])

    assert result.exit_code == 1
    assert "Invalid manifest" in result.output


def test_build_html_writes_output(project_directory: Path) -> None:
    result = runner.invoke(
        app, ["--project", str(project_directory), "build", "--format", "html"]
    )

    assert result.exit_code == 0
    assert (project_directory / "build" / "html" / "index.html").is_file()
    html = (project_directory / "build" / "html" / "index.html").read_text(
        encoding="utf-8"
    )
    stylesheet = (project_directory / "build" / "html" / "style.css").read_text(
        encoding="utf-8"
    )
    assert html.count('href="style.css"') == 1
    assert stylesheet.index("Livrel — Shared HTML base styles") < stylesheet.index(
        "FR-PAR-001"
    )
    assert stylesheet.count("@media print") == 4
    assert "Built HTML" in result.output


def test_editorial_rules_lists_the_selected_profile_catalogue(
    project_directory: Path,
) -> None:
    result = runner.invoke(
        app, ["--project", str(project_directory), "editorial", "rules"]
    )

    assert result.exit_code == 0
    assert "Profile: livrel-fr" in result.output
    rule_ids = (
        "FR-EPG-001",
        "FR-PUN-001",
        "FR-PAR-001",
        "FR-EPG-002",
        "FR-TIT-001",
        "FR-CIT-001",
        "FR-SEP-001",
        "FR-VER-001",
        "FR-BLK-001",
    )
    assert [result.output.index(rule_id) for rule_id in rule_ids] == sorted(
        result.output.index(rule_id) for rule_id in rule_ids
    )


def test_clean_removes_only_project_build_directory(project_directory: Path) -> None:
    build_directory = project_directory / "build"
    build_directory.mkdir()
    generated_file = build_directory / "index.html"
    generated_file.write_text("generated", encoding="utf-8")

    result = runner.invoke(app, ["--project", str(project_directory), "clean"])

    assert result.exit_code == 0
    assert not build_directory.exists()
    assert "Removed" in result.output


def test_clean_does_not_follow_build_symlink(
    project_directory: Path, tmp_path: Path
) -> None:
    outside_directory = tmp_path / "outside-build"
    outside_directory.mkdir()
    protected_file = outside_directory / "protected.txt"
    protected_file.write_text("keep", encoding="utf-8")
    (project_directory / "build").symlink_to(
        outside_directory, target_is_directory=True
    )

    result = runner.invoke(app, ["--project", str(project_directory), "clean"])

    assert result.exit_code == 2
    assert protected_file.exists()


def test_validate_strict_and_json_output(project_directory: Path) -> None:
    extra_path = project_directory / "text" / "extra.md"
    extra_path.write_text("Undeclared.", encoding="utf-8")

    normal_result = runner.invoke(
        app, ["--project", str(project_directory), "validate"]
    )
    strict_result = runner.invoke(
        app, ["--project", str(project_directory), "validate", "--strict"]
    )
    json_result = runner.invoke(
        app,
        [
            "--project",
            str(project_directory),
            "validate",
            "--strict",
            "--format",
            "json",
        ],
    )

    payload = json.loads(json_result.output)
    assert normal_result.exit_code == 0
    assert strict_result.exit_code == 1
    assert json_result.exit_code == 1
    assert payload["blocking"] is True
    assert payload["diagnostics"][0]["code"] == "SRC003"
