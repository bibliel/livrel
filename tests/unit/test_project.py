from __future__ import annotations

from pathlib import Path

import pytest

from livrel.project import ProjectNotFoundError, discover_project


def test_discovers_manifest_from_nested_directory(project_directory: Path) -> None:
    nested_directory = project_directory / "text" / "nested"
    nested_directory.mkdir(parents=True)

    project = discover_project(start_path=nested_directory)

    assert project.root == project_directory


def test_explicit_project_selection(project_directory: Path, tmp_path: Path) -> None:
    project = discover_project(project_path=project_directory, start_path=tmp_path)

    assert project.manifest_path == project_directory / "edition.yaml"


def test_reports_missing_manifest(tmp_path: Path) -> None:
    with pytest.raises(ProjectNotFoundError, match="Could not find"):
        discover_project(start_path=tmp_path)
