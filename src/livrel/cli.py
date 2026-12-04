"""Typer command-line interface for Livrel."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Annotated, NoReturn

import typer

from livrel import __version__
from livrel.diagnostics import render_diagnostics
from livrel.document import build_document
from livrel.editorial.registry import get_profile
from livrel.html import HtmlRenderError, render_document, render_stylesheet
from livrel.inspector import inspect_document
from livrel.manifest import ManifestConfigurationError, ManifestValidationError
from livrel.markdown import MarkdownConfigurationError, MarkdownValidationError
from livrel.project import (
    Project,
    ProjectError,
    clean_build_directory,
    discover_project,
)
from livrel.serialization import (
    SerializationError,
    deserialize_document,
    serialize_document,
)
from livrel.validation import validate_project

app = typer.Typer(help="Produce high-quality digital literary editions.")
ast_app = typer.Typer(help="Inspect generated semantic AST documents.")
editorial_app = typer.Typer(help="Inspect the selected editorial profile.")
app.add_typer(ast_app, name="ast")
app.add_typer(editorial_app, name="editorial")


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
    except MarkdownValidationError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=1) from error
    except (
        ManifestConfigurationError,
        MarkdownConfigurationError,
        ProjectError,
        SerializationError,
        HtmlRenderError,
    ) as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(code=2) from error
    raise typer.Exit(code=0)


def _get_project(project_path: Path | None) -> Project:
    """Resolve a project and validate its manifest."""
    project = discover_project(project_path)
    project.load_manifest()
    return project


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
    strict: Annotated[
        bool,
        typer.Option("--strict", help="Treat warnings as blocking."),
    ] = False,
    format: Annotated[
        str,
        typer.Option("--format", help="Validation output format: text or json."),
    ] = "text",
    project: Annotated[
        Path | None,
        typer.Option("--project", help="Path to the project directory."),
    ] = None,
) -> None:
    """Validate the project manifest and declared sources."""

    def action() -> None:
        if format not in {"text", "json"}:
            raise ProjectError(f"Unsupported validation output format: {format}")
        resolved_project = discover_project(_selected_project(ctx, project))
        result = validate_project(resolved_project)
        if format == "json":
            typer.echo(result.to_json(strict))
        else:
            typer.echo(render_diagnostics(result))
        if result.is_blocking(strict):
            raise typer.Exit(code=1)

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
        resolved_project = _get_project(_selected_project(ctx, project))
        if format == "ast":
            document = build_document(resolved_project)
            output_path = _ast_output_path(resolved_project)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                serialize_document(document, resolved_project.root), encoding="utf-8"
            )
            typer.echo(f"Built AST: {output_path}")
            return
        if format == "html":
            document = build_document(resolved_project)
            manifest = resolved_project.load_manifest()
            profile = get_profile(manifest.edition.editorial_profile)
            transformed_document = profile.transform(document)
            output_path = _html_output_path(resolved_project)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                render_document(transformed_document, manifest),
                encoding="utf-8",
            )
            (output_path.parent / "style.css").write_text(
                render_stylesheet(profile), encoding="utf-8"
            )
            typer.echo(f"Built HTML: {output_path}")
            return
        if format != "html":
            raise ProjectError(f"Unsupported output format: {format}")

    _run(action)


def _ast_output_path(project: Project) -> Path:
    """Return a safe project-local path for the generated AST JSON."""
    build_directory = project.root / "build"
    ast_directory = build_directory / "ast"
    if build_directory.is_symlink() or ast_directory.is_symlink():
        raise ProjectError("Refusing to write generated files through a symbolic link.")
    return ast_directory / "document.json"


def _html_output_path(project: Project) -> Path:
    build_directory = project.root / "build"
    html_directory = build_directory / "html"
    if build_directory.is_symlink() or html_directory.is_symlink():
        raise ProjectError("Refusing to write generated files through a symbolic link.")
    return html_directory / "index.html"


@editorial_app.command("rules")
def editorial_rules(
    ctx: typer.Context,
    project: Annotated[
        Path | None,
        typer.Option("--project", help="Path to the project directory."),
    ] = None,
) -> None:
    """List editorial rules selected by the project manifest."""

    def action() -> None:
        resolved_project = _get_project(_selected_project(ctx, project))
        manifest = resolved_project.load_manifest()
        profile = get_profile(manifest.edition.editorial_profile)
        typer.echo(f"Profile: {profile.name}")
        for rule in profile.catalogue:
            typer.echo(f"\n{rule.id}  {rule.title}\n  {rule.description}")
            if rule.reference is not None:
                typer.echo(f"  Reference: {rule.reference}")

    _run(action)


@ast_app.command("show")
def ast_show(
    ctx: typer.Context,
    details: Annotated[
        bool,
        typer.Option("--details", help="Show complete text and source locations."),
    ] = False,
    project: Annotated[
        Path | None,
        typer.Option("--project", help="Path to the project directory."),
    ] = None,
) -> None:
    """Display the generated semantic AST as a tree."""

    def action() -> None:
        resolved_project = discover_project(_selected_project(ctx, project))
        ast_path = _ast_output_path(resolved_project)
        if not ast_path.is_file():
            raise ProjectError(f"Generated AST file not found: {ast_path}")
        try:
            payload = ast_path.read_text(encoding="utf-8")
        except UnicodeDecodeError as error:
            raise ProjectError(
                f"Generated AST file is not valid UTF-8: {ast_path}"
            ) from error
        except OSError as error:
            raise ProjectError(f"Cannot read generated AST file: {ast_path}") from error
        document = deserialize_document(payload, resolved_project.root)
        typer.echo(inspect_document(document, details=details))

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
