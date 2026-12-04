"""Project validation pipeline and semantic validation rules."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

from livrel.ast import (
    Block,
    BulletList,
    Emphasis,
    Epigraph,
    Heading,
    Inline,
    Link,
    ListItem,
    OrderedList,
    Paragraph,
    Quotation,
    SemanticBlock,
    Strong,
    ThematicBreak,
)
from livrel.diagnostics import (
    Diagnostic,
    DiagnosticLocation,
    ValidationResult,
    diagnostic,
)
from livrel.manifest import ManifestValidationError
from livrel.markdown import MarkdownValidationError, parse_markdown, read_markdown
from livrel.project import Project

_TODO_COMMENT = re.compile(r"<!--\s*(TODO|FIXME)\b", re.IGNORECASE)


def validate_project(project: Project) -> ValidationResult:
    """Validate a project and collect all independent diagnostics."""
    try:
        manifest = project.load_manifest()
    except ManifestValidationError as error:
        return ValidationResult(
            diagnostics=(
                diagnostic(
                    "MAN001",
                    location=DiagnosticLocation(Path("edition.yaml")),
                    detail=str(error),
                ),
            )
        )

    diagnostics: list[Diagnostic] = []
    root = project.root.resolve()
    declared_paths = {Path(item.path) for item in manifest.content}
    diagnostics.extend(_find_undeclared_sources(root, declared_paths))

    for declaration in manifest.content:
        source_path = root / declaration.path
        location = DiagnosticLocation(Path(declaration.path))
        if not source_path.is_file():
            diagnostics.append(
                diagnostic("SRC001", location=location, path=declaration.path)
            )
            continue
        text = read_markdown(source_path)
        if not text.strip():
            diagnostics.append(
                diagnostic("SRC002", location=location, path=declaration.path)
            )
            continue
        diagnostics.extend(_todo_diagnostics(text, Path(declaration.path)))
        try:
            blocks = parse_markdown(text, source_path)
        except MarkdownValidationError as error:
            diagnostics.append(_markdown_diagnostic(error, Path(declaration.path)))
            continue
        diagnostics.extend(_source_diagnostics(blocks, Path(declaration.path)))
        diagnostics.extend(_link_diagnostics(blocks, source_path, root))

    return ValidationResult(diagnostics=tuple(diagnostics))


def _find_undeclared_sources(root: Path, declared_paths: set[Path]) -> list[Diagnostic]:
    """Return warnings for Markdown files in text/ absent from the manifest."""
    text_directory = root / "text"
    if not text_directory.is_dir():
        return []
    diagnostics = []
    for path in sorted(text_directory.rglob("*.md")):
        resolved = path.resolve()
        if not resolved.is_relative_to(root) or not path.is_file():
            continue
        relative_path = path.relative_to(root)
        if relative_path not in declared_paths:
            diagnostics.append(
                diagnostic(
                    "SRC003",
                    location=DiagnosticLocation(relative_path),
                    path=relative_path.as_posix(),
                )
            )
    return diagnostics


def _todo_diagnostics(text: str, source_path: Path) -> list[Diagnostic]:
    """Return warnings for TODO and FIXME HTML comments."""
    diagnostics = []
    for match in _TODO_COMMENT.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        diagnostics.append(
            diagnostic(
                "STR003",
                location=DiagnosticLocation(source_path, line=line),
                marker=match.group(1).upper(),
            )
        )
    return diagnostics


def _markdown_diagnostic(
    error: MarkdownValidationError, source_path: Path
) -> Diagnostic:
    """Map existing parser errors to validation diagnostics."""
    message = str(error)
    if "multiple H1" in message or "at most one H1" in message:
        return diagnostic(
            "STR001",
            location=DiagnosticLocation(source_path),
            path=source_path.as_posix(),
        )
    if "translation directives cannot be empty" in message:
        return diagnostic("TRN002", location=DiagnosticLocation(source_path))
    if (
        "translation directives are only supported" in message
        or "multiple translations" in message
        or "cannot follow a translation" in message
    ):
        return diagnostic("TRN003", location=DiagnosticLocation(source_path))
    if "translation" in message:
        return diagnostic(
            "TRN001",
            location=DiagnosticLocation(source_path),
            detail=message,
        )
    if "epigraph directives cannot be empty" in message:
        return diagnostic("EPG002", location=DiagnosticLocation(source_path))
    if "epigraph directives cannot be nested" in message:
        return diagnostic("EPG003", location=DiagnosticLocation(source_path))
    if "epigraph" in message:
        return diagnostic(
            "EPG001",
            location=DiagnosticLocation(source_path),
            detail=message,
        )
    if "semantic blocks cannot be empty" in message:
        return diagnostic("BLK002", location=DiagnosticLocation(source_path))
    if "semantic blocks cannot be nested" in message:
        return diagnostic("BLK003", location=DiagnosticLocation(source_path))
    if "semantic block" in message:
        return diagnostic(
            "BLK001", location=DiagnosticLocation(source_path), detail=message
        )
    return diagnostic(
        "MD001",
        location=DiagnosticLocation(source_path),
        detail=message,
    )


def _source_diagnostics(
    blocks: tuple[Block, ...], source_path: Path
) -> list[Diagnostic]:
    """Validate source-level structural rules using parsed AST blocks."""
    diagnostics: list[Diagnostic] = []
    headings = [block for block in blocks if isinstance(block, Heading)]
    if len(blocks) == 1 and len(headings) == 1:
        diagnostics.append(
            diagnostic(
                "SRC004",
                location=_location(headings[0], source_path),
                path=source_path.as_posix(),
            )
        )
    previous_level: int | None = None
    for heading in headings:
        if previous_level is not None and heading.level > previous_level + 1:
            diagnostics.append(
                diagnostic(
                    "STR002",
                    location=_location(heading, source_path),
                    previous_level=previous_level,
                    current_level=heading.level,
                )
            )
        previous_level = heading.level
    return diagnostics


def _link_diagnostics(
    blocks: tuple[Block, ...], source_path: Path, project_root: Path
) -> list[Diagnostic]:
    """Validate relative Markdown links and unsupported fragment anchors."""
    diagnostics: list[Diagnostic] = []
    for link in _links_in_blocks(blocks):
        destination = link.destination
        if destination.startswith(("http://", "https://")):
            continue
        path_part, separator, fragment = destination.partition("#")
        target = (
            source_path if not path_part else (source_path.parent / unquote(path_part))
        )
        resolved_target = target.resolve(strict=False)
        location = _location(link, source_path.relative_to(project_root))
        if (
            Path(path_part).is_absolute()
            or not resolved_target.is_relative_to(project_root)
            or not resolved_target.is_file()
        ):
            diagnostics.append(
                diagnostic("LNK001", location=location, destination=destination)
            )
            continue
        if separator and fragment:
            diagnostics.append(
                diagnostic("LNK002", location=location, fragment=fragment)
            )
    return diagnostics


def _links_in_blocks(blocks: tuple[Block, ...]) -> tuple[Link, ...]:
    """Return links in source order from a sequence of AST blocks."""
    links: list[Link] = []
    for block in blocks:
        links.extend(_links_in_block(block))
    return tuple(links)


def _links_in_block(block: Block) -> tuple[Link, ...]:
    if isinstance(block, (Heading, Paragraph)):
        return _links_in_inline(block.children)
    if isinstance(block, Quotation):
        return _links_in_blocks(block.children)
    if isinstance(block, Epigraph):
        links = list(_links_in_blocks(block.children))
        if block.translation is not None:
            links.extend(_links_in_blocks(block.translation.children))
        return tuple(links)
    if isinstance(block, SemanticBlock):
        return _links_in_blocks(
            tuple(
                child
                for child in block.children
                if isinstance(
                    child,
                    (
                        Heading,
                        Paragraph,
                        ThematicBreak,
                        Epigraph,
                        SemanticBlock,
                        Quotation,
                        BulletList,
                        OrderedList,
                    ),
                )
            )
        )
    if isinstance(block, (BulletList, OrderedList)):
        return tuple(link for item in block.items for link in _links_in_item(item))
    return ()


def _links_in_item(item: ListItem) -> tuple[Link, ...]:
    return _links_in_blocks(item.children)


def _links_in_inline(nodes: tuple[Inline, ...]) -> tuple[Link, ...]:
    links: list[Link] = []
    for node in nodes:
        if isinstance(node, Link):
            links.append(node)
            links.extend(_links_in_inline(node.children))
        elif isinstance(node, (Emphasis, Strong)):
            links.extend(_links_in_inline(node.children))
    return tuple(links)


def _location(node: Heading | Link, source_path: Path) -> DiagnosticLocation:
    return DiagnosticLocation(
        file=source_path,
        line=node.location.line,
        column=node.location.column,
    )
