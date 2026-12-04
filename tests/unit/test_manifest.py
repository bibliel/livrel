from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from livrel.manifest import (
    ManifestConfigurationError,
    ManifestValidationError,
    load_manifest,
)


def test_loads_valid_manifest(project_directory: Path) -> None:
    manifest = load_manifest(project_directory / "edition.yaml", project_directory)

    assert manifest.work.title == "Twenty Thousand Leagues Under the Seas"
    assert manifest.work.first_published == 1870
    assert manifest.edition.publication_date == date(2026, 12, 3)


def test_optional_edition_fields_are_not_required(tmp_path: Path) -> None:
    manifest_path = tmp_path / "edition.yaml"
    manifest_path.write_text(
        """\
work:
  title: Title
  author: Author
  language: en
edition: {}
content:
  - type: dedication
    path: text/dedication.md
""",
        encoding="utf-8",
    )

    manifest = load_manifest(manifest_path, tmp_path)

    assert manifest.edition.title is None
    assert manifest.edition.contributors == []
    assert manifest.edition.editorial_profile == "livrel-fr"


def test_accepts_the_livrel_fr_editorial_profile(tmp_path: Path) -> None:
    manifest_path = tmp_path / "edition.yaml"
    manifest_path.write_text(
        """\
work: {title: Title, author: Author, language: en}
edition: {editorial_profile: livrel-fr}
content: []
""",
        encoding="utf-8",
    )

    manifest = load_manifest(manifest_path, tmp_path)

    assert manifest.edition.editorial_profile == "livrel-fr"


@pytest.mark.parametrize("profile", ["unknown", 42])
def test_rejects_unknown_or_invalid_editorial_profiles(
    tmp_path: Path, profile: str | int
) -> None:
    manifest_path = tmp_path / "edition.yaml"
    manifest_path.write_text(
        f"""\
work: {{title: Title, author: Author, language: en}}
edition: {{editorial_profile: {profile!r}}}
content: []
""",
        encoding="utf-8",
    )

    with pytest.raises(ManifestValidationError, match="editorial_profile"):
        load_manifest(manifest_path, tmp_path)


def test_accepts_work_as_a_content_unit_type(tmp_path: Path) -> None:
    manifest_path = tmp_path / "edition.yaml"
    manifest_path.write_text(
        """\
work: {title: Title, author: Author, language: fr}
edition: {}
content:
  - type: work
    path: text/work.md
""",
        encoding="utf-8",
    )

    manifest = load_manifest(manifest_path, tmp_path)

    assert manifest.content[0].type == "work"


def test_accepts_restricted_contributor_roles(tmp_path: Path) -> None:
    manifest_path = tmp_path / "edition.yaml"
    manifest_path.write_text(
        """\
work: {title: Title, author: Author, language: en}
edition:
  contributors:
    - {name: Editor, role: editor}
    - {name: Translator, role: translator}
    - {name: Illustrator, role: illustrator}
content: []
""",
        encoding="utf-8",
    )

    manifest = load_manifest(manifest_path, tmp_path)

    assert [contributor.role for contributor in manifest.edition.contributors] == [
        "editor",
        "translator",
        "illustrator",
    ]


def test_rejects_unknown_contributor_role(tmp_path: Path) -> None:
    manifest_path = tmp_path / "edition.yaml"
    manifest_path.write_text(
        """\
work: {title: Title, author: Author, language: en}
edition:
  contributors:
    - {name: Proofreader, role: proofreader}
content: []
""",
        encoding="utf-8",
    )

    with pytest.raises(ManifestValidationError, match="contributors"):
        load_manifest(manifest_path, tmp_path)


def test_rejects_unknown_fields(project_directory: Path) -> None:
    manifest_path = project_directory / "edition.yaml"
    manifest_path.write_text(
        manifest_path.read_text(encoding="utf-8") + "\nunknown_field: true\n",
        encoding="utf-8",
    )

    with pytest.raises(ManifestValidationError, match="unknown_field"):
        load_manifest(manifest_path, project_directory)


def test_rejects_invalid_yaml(tmp_path: Path) -> None:
    manifest_path = tmp_path / "edition.yaml"
    manifest_path.write_text("work: [unclosed", encoding="utf-8")

    with pytest.raises(ManifestConfigurationError, match="invalid YAML"):
        load_manifest(manifest_path, tmp_path)


def test_rejects_invalid_utf8(tmp_path: Path) -> None:
    manifest_path = tmp_path / "edition.yaml"
    manifest_path.write_bytes(b"\xff\xfe")

    with pytest.raises(ManifestConfigurationError, match="UTF-8"):
        load_manifest(manifest_path, tmp_path)


@pytest.mark.parametrize("path", ["/tmp/chapter.md", "../chapter.md"])
def test_rejects_absolute_and_traversal_paths(tmp_path: Path, path: str) -> None:
    manifest_path = tmp_path / "edition.yaml"
    manifest_path.write_text(
        f"""\
work: {{title: Title, author: Author, language: en}}
edition: {{}}
content:
  - type: chapter
    path: {path!r}
""",
        encoding="utf-8",
    )

    with pytest.raises(ManifestValidationError):
        load_manifest(manifest_path, tmp_path)


def test_rejects_duplicate_content_paths(tmp_path: Path) -> None:
    manifest_path = tmp_path / "edition.yaml"
    manifest_path.write_text(
        """\
work: {title: Title, author: Author, language: en}
edition: {}
content:
  - type: chapter
    path: text/chapter.md
  - type: preface
    path: text/chapter.md
""",
        encoding="utf-8",
    )

    with pytest.raises(ManifestValidationError, match="unique"):
        load_manifest(manifest_path, tmp_path)


def test_rejects_symlink_to_outside_project(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside"
    outside.mkdir(exist_ok=True)
    (tmp_path / "text").symlink_to(outside, target_is_directory=True)
    manifest_path = tmp_path / "edition.yaml"
    manifest_path.write_text(
        """\
work: {title: Title, author: Author, language: en}
edition: {}
content:
  - type: chapter
    path: text/chapter.md
""",
        encoding="utf-8",
    )

    with pytest.raises(ManifestValidationError, match="escapes"):
        load_manifest(manifest_path, tmp_path)
