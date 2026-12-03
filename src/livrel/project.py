"""Project discovery and project-level operations."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from livrel.manifest import Manifest, load_manifest

MANIFEST_FILENAME = "edition.yaml"


class ProjectError(Exception):
    """Base exception for expected project errors."""

    exit_code = 2


class ProjectNotFoundError(ProjectError):
    """Raised when no project manifest can be found."""


class CleanupError(ProjectError):
    """Raised when cleanup cannot be performed safely."""


@dataclass(frozen=True)
class Project:
    """A resolved Livrel project."""

    root: Path
    manifest_path: Path

    def load_manifest(self) -> Manifest:
        """Load the project manifest."""
        return load_manifest(self.manifest_path, self.root)


def discover_project(
    project_path: Path | None = None, start_path: Path | None = None
) -> Project:
    """Discover a project from an explicit root or by walking ancestors."""
    if project_path is not None:
        root = project_path.expanduser().resolve()
        if not root.is_dir():
            raise ProjectNotFoundError(f"Project directory does not exist: {root}")
        return _project_at_root(root)

    current = (start_path or Path.cwd()).resolve()
    for directory in (current, *current.parents):
        manifest_path = directory / MANIFEST_FILENAME
        if manifest_path.is_file():
            return Project(root=directory, manifest_path=manifest_path)
    raise ProjectNotFoundError(
        f"Could not find {MANIFEST_FILENAME} in the current directory or its parents."
    )


def clean_build_directory(project: Project) -> bool:
    """Remove the project-local build directory, if it exists."""
    build_directory = project.root / "build"
    if build_directory.is_symlink():
        raise CleanupError("Refusing to remove a symbolic link named build.")
    if not build_directory.exists():
        return False
    if not build_directory.is_dir():
        raise CleanupError("The project build path is not a directory.")
    shutil.rmtree(build_directory)
    return True


def _project_at_root(root: Path) -> Project:
    """Return a project rooted at an explicitly selected directory."""
    manifest_path = root / MANIFEST_FILENAME
    if not manifest_path.is_file():
        raise ProjectNotFoundError(f"Could not find {MANIFEST_FILENAME} in {root}.")
    return Project(root=root, manifest_path=manifest_path)
