"""Typer command-line interface for Livrel."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated, NoReturn

import typer

from livrel import __version__
from livrel.manifest import ManifestConfigurationError, ManifestValidationError
from livrel.project import ProjectError, clean_build_directory, discover_project

app = typer.Typer(help="Produce high-quality digital literary editions.")


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main(
    ctx: typer.Context,
    project: Annotated[
        Path | None,
        typer.Option("--project", help="Path to the project directory."),
    ] = None,
    version: Annotated[
        bool | None,
        typer.Option(
            "--version",
            callback=_version_callback,
            is_eager=True,
            help="Show the Livrel version and exit.",
        ),
    ] = None,
) -> None:
    """Livrel command-line application."""
    ctx.ensure_object(dict)
    ctx.obj["project"] = project
    del version


def _run(action: Callable[[], None]) -> NoReturn:
    """Execute a command action and map expected errors to CLI exit codes."""
    try:
        action()
    except ManifestValidationError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    except (ManifestConfigurationError, ProjectError) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=2) from error
    raise typer.Exit(code=0)


def _get_project(project_path: Path | None) -> tuple[Path, object]:
    """Resolve and load a project, returning its root and manifest."""
    project = discover_project(project_path)
    return project.root, project.load_manifest()


def _selected_project(
    context: typer.Context, command_project: Path | None
) -> Path | None:
    """Return a command option or the global project option."""
    if command_project is not None:
        return command_project
    context_project = context.obj.get("project")
    return context_project if isinstance(context_project, Path) else None


@app.command()
def validate(
    ctx: typer.Context,
    project: Annotated[
        Path | None,
        typer.Option("--project", help="Path to the project directory."),
    ] = None,
) -> None:
    """Validate the project manifest."""

    def action() -> None:
        root, _ = _get_project(_selected_project(ctx, project))
        typer.echo(f"Manifest is valid: {root / 'edition.yaml'}")

    _run(action)


@app.command()
def build(
    ctx: typer.Context,
    format: Annotated[
        str, typer.Option("--format", help="Output format to build.")
    ] = "html",
    project: Annotated[
        Path | None,
        typer.Option("--project", help="Path to the project directory."),
    ] = None,
) -> None:
    """Validate a project before building an output format."""

    def action() -> None:
        _get_project(_selected_project(ctx, project))
        if format != "html":
            raise ProjectError(f"Unsupported output format: {format}")
        raise ProjectError("HTML generation is not implemented yet.")

    _run(action)


@app.command()
def clean(
    ctx: typer.Context,
    project: Annotated[
        Path | None,
        typer.Option("--project", help="Path to the project directory."),
    ] = None,
) -> None:
    """Remove the project's generated build directory."""

    def action() -> None:
        resolved_project = discover_project(_selected_project(ctx, project))
        if clean_build_directory(resolved_project):
            typer.echo(f"Removed {resolved_project.root / 'build'}")
        else:
            typer.echo("Nothing to clean.")

    _run(action)
