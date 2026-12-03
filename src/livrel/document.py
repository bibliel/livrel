"""Document assembly from a resolved Livrel project."""

from __future__ import annotations

from pathlib import Path

from livrel.ast import (
    Block,
    ContentUnit,
    Document,
    Emphasis,
    Heading,
    Inline,
    Paragraph,
    Section,
)
from livrel.markdown import heading_metadata, parse_markdown, read_markdown
from livrel.project import Project


def build_document(project: Project) -> Document:
    """Build a semantic document from the manifest-declared Markdown sources."""
    manifest = project.load_manifest()
    units = []
    for declaration in manifest.content:
        source_path = (project.root / declaration.path).resolve()
        blocks = parse_markdown(read_markdown(source_path), source_path)
        units.append(_build_content_unit(declaration.type, source_path, blocks))
    return Document(content=tuple(units))


def _build_content_unit(
    unit_type: str, source_path: Path, blocks: tuple[Block, ...]
) -> ContentUnit:
    """Create one content unit and nest level-two through level-six sections."""
    h1 = next(
        (block for block in blocks if isinstance(block, Heading) and block.level == 1),
        None,
    )
    number, title = heading_metadata(h1) if h1 is not None else (None, None)
    subtitle, subtitle_paragraph = _subtitle_after_h1(blocks, h1)
    body = tuple(
        block for block in blocks if block is not h1 and block is not subtitle_paragraph
    )
    return ContentUnit(
        unit_type=unit_type,
        source_path=source_path,
        heading=h1,
        number=number,
        title=title,
        subtitle=subtitle,
        children=_nest_sections(body),
    )


def _subtitle_after_h1(
    blocks: tuple[Block, ...], h1: Heading | None
) -> tuple[tuple[Inline, ...] | None, Paragraph | None]:
    """Extract a standalone italic paragraph directly after the H1."""
    if h1 is None:
        return None, None
    index = blocks.index(h1)
    if index + 1 >= len(blocks) or not isinstance(blocks[index + 1], Paragraph):
        return None, None
    paragraph = blocks[index + 1]
    if len(paragraph.children) != 1:
        return None, None
    child = paragraph.children[0]
    if not isinstance(child, Emphasis):
        return None, None
    return child.children, paragraph


def _nest_sections(blocks: tuple[Block, ...]) -> tuple[Block | Section, ...]:
    """Convert heading blocks into nested sections while preserving order."""
    children, _ = _collect_section_children(blocks, 0, 2)
    return children


def _collect_section_children(
    blocks: tuple[Block, ...], index: int, minimum_level: int
) -> tuple[tuple[Block | Section, ...], int]:
    """Collect blocks until a heading belonging to a parent section is reached."""
    children: list[Block | Section] = []
    while index < len(blocks):
        block = blocks[index]
        if isinstance(block, Heading) and block.level >= 2:
            if block.level < minimum_level:
                break
            nested, index = _collect_section_children(
                blocks, index + 1, block.level + 1
            )
            children.append(Section(heading=block, children=nested))
        else:
            children.append(block)
            index += 1
    return tuple(children), index
