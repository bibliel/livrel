"""Manifest models and loading utilities."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationError,
    field_validator,
    model_validator,
)

type BibliographicDate = int | date
type ContributorRole = Literal["editor", "translator", "illustrator"]
type ContentType = Literal[
    "chapter", "part", "book-division", "preface", "dedication", "work"
]


class ManifestError(Exception):
    """Base exception for expected manifest errors."""


class ManifestValidationError(ManifestError):
    """Raised when a manifest does not satisfy the Livrel schema."""


class ManifestConfigurationError(ManifestError):
    """Raised when a manifest cannot be read or parsed."""


class StrictModel(BaseModel):
    """Base model that rejects fields outside the current schema."""

    model_config = ConfigDict(extra="forbid")


class Work(StrictModel):
    """Bibliographic information about the original work."""

    title: str
    author: str
    language: str
    first_published: BibliographicDate | None = None


class Source(StrictModel):
    """Information about a source edition."""

    description: str | None = None
    publication_date: BibliographicDate | None = None


class Contributor(StrictModel):
    """A contributor to the current edition."""

    name: str
    role: ContributorRole


class Edition(StrictModel):
    """Information about the Livrel edition."""

    title: str | None = None
    publisher: str | None = None
    publication_date: date | None = None
    source: Source | None = None
    contributors: list[Contributor] = Field(default_factory=list)
    editorial_profile: str = "livrel-fr"

    @field_validator("editorial_profile")
    @classmethod
    def editorial_profile_must_be_registered(cls, value: str) -> str:
        """Reject unavailable editorial profiles."""
        from livrel.editorial.registry import EditorialProfileError, get_profile

        try:
            get_profile(value)
        except EditorialProfileError as error:
            raise ValueError(str(error)) from error
        return value


class ContentUnit(StrictModel):
    """A source file declared by the edition."""

    type: ContentType
    path: str

    @field_validator("path")
    @classmethod
    def path_must_be_relative_and_contained(cls, value: str) -> str:
        """Reject absolute paths and lexical traversal."""
        path = Path(value)
        if path.is_absolute():
            raise ValueError("must be relative to the project root")
        if ".." in path.parts:
            raise ValueError("must not contain directory traversal")
        if value in {"", "."}:
            raise ValueError("must name a source file")
        return value


class Manifest(StrictModel):
    """The complete edition manifest."""

    work: Work
    edition: Edition
    content: list[ContentUnit]

    @model_validator(mode="after")
    def content_paths_must_be_unique(self) -> Manifest:
        """Reject declarations that name the same normalized source path."""
        paths = [str(Path(unit.path)) for unit in self.content]
        if len(paths) != len(set(paths)):
            raise ValueError("content paths must be unique")
        return self


def load_manifest(manifest_path: Path, project_root: Path) -> Manifest:
    """Load, validate, and safety-check an edition manifest."""
    try:
        text = manifest_path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise ManifestConfigurationError(
            f"Manifest is not valid UTF-8: {manifest_path}"
        ) from error
    except OSError as error:
        raise ManifestConfigurationError(
            f"Cannot read manifest: {manifest_path}"
        ) from error

    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as error:
        raise ManifestConfigurationError(
            f"Manifest contains invalid YAML: {manifest_path}"
        ) from error

    try:
        manifest = Manifest.model_validate(data)
    except ValidationError as error:
        raise ManifestValidationError(_format_validation_error(error)) from error

    _validate_resolved_content_paths(manifest, project_root)
    return manifest


def _format_validation_error(error: ValidationError) -> str:
    """Render a concise, user-facing Pydantic validation error."""
    details = []
    for item in error.errors():
        location = ".".join(str(part) for part in item["loc"])
        details.append(f"{location}: {item['msg']}")
    return "Invalid manifest:\n" + "\n".join(details)


def _validate_resolved_content_paths(manifest: Manifest, project_root: Path) -> None:
    """Ensure path resolution cannot leave the project root."""
    root = project_root.resolve()
    for content_unit in manifest.content:
        resolved_path = (root / content_unit.path).resolve(strict=False)
        if not resolved_path.is_relative_to(root):
            raise ManifestValidationError(
                f"Content path escapes the project root: {content_unit.path}"
            )
