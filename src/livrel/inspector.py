"""Human-readable rendering of the Livrel semantic AST."""

from __future__ import annotations

from dataclasses import dataclass

from livrel.ast import (
    Abbreviation,
    BulletList,
    ContentUnit,
    Document,
    Emphasis,
    Epigraph,
    EpigraphTranslation,
    Heading,
    Inline,
    LanguageSpan,
    Line,
    LineBreak,
    Link,
    ListItem,
    OrderedList,
    Paragraph,
    Quotation,
    Section,
    SemanticBlock,
    SourceLocation,
    Stanza,
    Strong,
    Text,
    ThematicBreak,
    Verse,
)


@dataclass(frozen=True)
class _Subtitle:
    """Inspector-only tree node for content-unit subtitle metadata."""

    children: tuple[Inline, ...]
    location: SourceLocation


type TreeNode = (
    Document
    | ContentUnit
    | Section
    | Heading
    | Paragraph
    | ThematicBreak
    | Epigraph
    | EpigraphTranslation
    | Quotation
    | BulletList
    | OrderedList
    | ListItem
    | Text
    | Emphasis
    | Strong
    | Link
    | Line
    | LineBreak
    | SemanticBlock
    | Verse
    | Stanza
    | LanguageSpan
    | Abbreviation
    | _Subtitle
)

_TEXT_LIMIT = 60


def inspect_document(document: Document, *, details: bool = False) -> str:
    """Return a hierarchical, human-readable representation of a document."""
    lines: list[str] = []
    _append_node(lines, document, "", "", details)
    return "\n".join(lines)


def _append_node(
    lines: list[str],
    node: TreeNode,
    prefix: str,
    branch: str,
    details: bool,
) -> None:
    """Append one node and recursively append its children."""
    lines.append(f"{prefix}{branch}{_describe_node(node, details)}")
    children = _children(node, details)
    child_prefix = prefix + (
        "" if not branch else "    " if branch == "└── " else "│   "
    )
    for index, child in enumerate(children):
        child_branch = "└── " if index == len(children) - 1 else "├── "
        _append_node(lines, child, child_prefix, child_branch, details)


def _describe_node(node: TreeNode, details: bool) -> str:
    """Produce a compact description for one AST node."""
    if isinstance(node, Document):
        return "Document"
    if isinstance(node, ContentUnit):
        metadata = [f"type={node.unit_type!r}"]
        if node.number is not None:
            metadata.append(f"number={node.number}")
        if node.title is not None:
            metadata.append(f"title={_display_text(node.title, details)}")
        if details:
            metadata.append(f"source={node.source_path}")
        return f"ContentUnit ({', '.join(metadata)})"
    if isinstance(node, Section):
        return "Section"
    if isinstance(node, Heading):
        return f"Heading (H{node.level}){_location_suffix(node.location, details)}"
    if isinstance(node, Paragraph):
        return f"Paragraph{_location_suffix(node.location, details)}"
    if isinstance(node, ThematicBreak):
        return f"ThematicBreak{_location_suffix(node.location, details)}"
    if isinstance(node, Epigraph):
        metadata = []
        if node.language is not None:
            metadata.append(f"lang={node.language!r}")
        if node.attribution is not None:
            if node.attribution.author is not None:
                metadata.append(f"author={node.attribution.author!r}")
            if node.attribution.source is not None:
                metadata.append(f"source={node.attribution.source!r}")
            if node.attribution.location is not None:
                metadata.append(f"location={node.attribution.location!r}")
        description = f"Epigraph ({', '.join(metadata)})" if metadata else "Epigraph"
        return f"{description}{_location_suffix(node.source_location, details)}"
    if isinstance(node, EpigraphTranslation):
        return (
            f"EpigraphTranslation (lang={node.language!r})"
            f"{_location_suffix(node.source_location, details)}"
        )
    if isinstance(node, SemanticBlock):
        metadata = [f"kind={node.kind!r}"]
        if node.language is not None:
            metadata.append(f"lang={node.language!r}")
        if node.preserve_lines:
            metadata.append("preserve_lines=True")
        return (
            f"SemanticBlock ({', '.join(metadata)})"
            f"{_location_suffix(node.location, details)}"
        )
    if isinstance(node, Line):
        return f"Line{_location_suffix(node.location, details)}"
    if isinstance(node, Verse):
        suffix = f" (lang={node.language!r})" if node.language else ""
        return f"Verse{suffix}{_location_suffix(node.location, details)}"
    if isinstance(node, Stanza):
        return f"Stanza{_location_suffix(node.location, details)}"
    if isinstance(node, LanguageSpan):
        return (
            f"LanguageSpan (lang={node.language!r})"
            f"{_location_suffix(node.location, details)}"
        )
    if isinstance(node, Abbreviation):
        return (
            f"Abbreviation (expansion={node.expansion!r})"
            f"{_location_suffix(node.location, details)}"
        )
    if isinstance(node, Quotation):
        return f"Quotation{_location_suffix(node.location, details)}"
    if isinstance(node, BulletList):
        return f"BulletList{_location_suffix(node.location, details)}"
    if isinstance(node, OrderedList):
        return (
            f"OrderedList (start={node.start})"
            f"{_location_suffix(node.location, details)}"
        )
    if isinstance(node, ListItem):
        return f"ListItem{_location_suffix(node.location, details)}"
    if isinstance(node, Text):
        return (
            f"Text {_display_text(node.value, details)}"
            f"{_location_suffix(node.location, details)}"
        )
    if isinstance(node, LineBreak):
        return f"LineBreak{_location_suffix(node.location, details)}"
    if isinstance(node, Emphasis):
        return f"Emphasis{_location_suffix(node.location, details)}"
    if isinstance(node, Strong):
        return f"Strong{_location_suffix(node.location, details)}"
    if isinstance(node, Link):
        return (
            f"Link (destination={node.destination!r})"
            f"{_location_suffix(node.location, details)}"
        )
    if isinstance(node, _Subtitle):
        return f"Subtitle{_location_suffix(node.location, details)}"
    raise TypeError(f"Unsupported AST node: {type(node).__name__}")


def _children(node: TreeNode, details: bool) -> tuple[TreeNode, ...]:
    """Return children in their original semantic order."""
    if isinstance(node, Document):
        return node.content
    if isinstance(node, ContentUnit):
        children: list[TreeNode] = []
        if node.heading is not None:
            children.append(node.heading)
        if node.subtitle is not None:
            children.append(
                _Subtitle(
                    children=node.subtitle,
                    location=_subtitle_location(node.subtitle),
                )
            )
        children.extend(node.children)
        return tuple(children)
    if isinstance(node, Section):
        return (node.heading, *node.children)
    if isinstance(
        node,
        (
            Heading,
            Paragraph,
            Emphasis,
            Strong,
            Link,
            Line,
            LanguageSpan,
            Abbreviation,
            _Subtitle,
        ),
    ):
        children = node.children
        return (
            children
            if details
            else tuple(
                child
                for child in children
                if not isinstance(child, Text) or child.value.strip()
            )
        )
    if isinstance(node, (Epigraph, SemanticBlock, Quotation, ListItem)):
        children = list(node.children)
        if isinstance(node, Epigraph) and node.translation is not None:
            children.append(node.translation)
        return tuple(children)
    if isinstance(node, EpigraphTranslation):
        return node.children
    if isinstance(node, Verse):
        return node.stanzas
    if isinstance(node, Stanza):
        return node.lines
    if isinstance(node, (BulletList, OrderedList)):
        return node.items
    return ()


def _display_text(value: str, details: bool) -> str:
    """Quote text, truncating it unless detailed output was requested."""
    if not details and len(value) > _TEXT_LIMIT:
        value = value[: _TEXT_LIMIT - 3] + "..."
    return repr(value)


def _subtitle_location(subtitle: tuple[Inline, ...]) -> SourceLocation:
    """Return the source location preserved by the subtitle's first inline node."""
    return subtitle[0].location


def _location_suffix(location: SourceLocation, details: bool) -> str:
    """Format a source location for normal or detailed output."""
    if details:
        column = f":{location.column}" if location.column is not None else ""
        return f" [{location.file}:{location.line}{column}]"
    return f" [line {location.line}]"
