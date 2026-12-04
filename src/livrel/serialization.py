"""Versioned JSON serialization for the Livrel semantic AST."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from livrel.ast import (
    Abbreviation,
    Attribution,
    Block,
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
from livrel.markdown import is_valid_language_tag

SCHEMA_VERSION = 1


class SerializationError(Exception):
    """Raised when an AST cannot be serialized or deserialized safely."""


def serialize_document(document: Document, project_root: Path) -> str:
    """Serialize a document as deterministic, versioned JSON."""
    payload = {
        "schema_version": SCHEMA_VERSION,
        "document": _serialize_node(document, project_root.resolve()),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def deserialize_document(payload: str, project_root: Path) -> Document:
    """Deserialize a versioned AST JSON document."""
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as error:
        raise SerializationError("Invalid AST JSON.") from error
    if not isinstance(data, dict):
        raise SerializationError("AST JSON root must be an object.")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise SerializationError(
            f"Unsupported AST schema version: {data.get('schema_version')!r}."
        )
    document = _deserialize_node(data.get("document"), project_root.resolve())
    if not isinstance(document, Document):
        raise SerializationError("AST JSON document must contain a document node.")
    return document


def _serialize_node(node: object, project_root: Path) -> dict[str, Any]:
    if isinstance(node, Document):
        return {
            "node_type": "document",
            "content": [_serialize_node(item, project_root) for item in node.content],
        }
    if isinstance(node, ContentUnit):
        return {
            "node_type": "content_unit",
            "unit_type": node.unit_type,
            "source_path": _relative_path(node.source_path, project_root),
            "heading": _serialize_optional(node.heading, project_root),
            "number": node.number,
            "title": node.title,
            "subtitle": _serialize_optional_nodes(node.subtitle, project_root),
            "children": [_serialize_node(item, project_root) for item in node.children],
        }
    if isinstance(node, Section):
        return {
            "node_type": "section",
            "heading": _serialize_node(node.heading, project_root),
            "children": [_serialize_node(item, project_root) for item in node.children],
        }
    if isinstance(node, Heading):
        return {
            "node_type": "heading",
            "level": node.level,
            "children": [_serialize_node(item, project_root) for item in node.children],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, Paragraph):
        return {
            "node_type": "paragraph",
            "children": [_serialize_node(item, project_root) for item in node.children],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, ThematicBreak):
        return {
            "node_type": "thematic_break",
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, Epigraph):
        return {
            "node_type": "epigraph",
            "children": [_serialize_node(item, project_root) for item in node.children],
            "language": node.language,
            "attribution": _serialize_attribution(node.attribution),
            "source_location": _serialize_location(node.source_location, project_root),
            "translation": _serialize_optional(node.translation, project_root),
        }
    if isinstance(node, EpigraphTranslation):
        return {
            "node_type": "epigraph_translation",
            "language": node.language,
            "children": [_serialize_node(item, project_root) for item in node.children],
            "source_location": _serialize_location(node.source_location, project_root),
        }
    if isinstance(node, SemanticBlock):
        return {
            "node_type": "semantic_block",
            "kind": node.kind,
            "language": node.language,
            "preserve_lines": node.preserve_lines,
            "children": [_serialize_node(item, project_root) for item in node.children],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, Line):
        return {
            "node_type": "line",
            "children": [_serialize_node(item, project_root) for item in node.children],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, Verse):
        return {
            "node_type": "verse",
            "language": node.language,
            "stanzas": [_serialize_node(item, project_root) for item in node.stanzas],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, Stanza):
        return {
            "node_type": "stanza",
            "lines": [_serialize_node(item, project_root) for item in node.lines],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, Quotation):
        return {
            "node_type": "quotation",
            "children": [_serialize_node(item, project_root) for item in node.children],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, BulletList):
        return {
            "node_type": "bullet_list",
            "items": [_serialize_node(item, project_root) for item in node.items],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, OrderedList):
        return {
            "node_type": "ordered_list",
            "start": node.start,
            "items": [_serialize_node(item, project_root) for item in node.items],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, ListItem):
        return {
            "node_type": "list_item",
            "children": [_serialize_node(item, project_root) for item in node.children],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, Text):
        return {
            "node_type": "text",
            "value": node.value,
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, LineBreak):
        return {
            "node_type": "line_break",
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, Emphasis):
        return {
            "node_type": "emphasis",
            "children": [_serialize_node(item, project_root) for item in node.children],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, Strong):
        return {
            "node_type": "strong",
            "children": [_serialize_node(item, project_root) for item in node.children],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, Link):
        return {
            "node_type": "link",
            "destination": node.destination,
            "title": node.title,
            "children": [_serialize_node(item, project_root) for item in node.children],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, LanguageSpan):
        return {
            "node_type": "language_span",
            "language": node.language,
            "children": [_serialize_node(item, project_root) for item in node.children],
            "location": _serialize_location(node.location, project_root),
        }
    if isinstance(node, Abbreviation):
        return {
            "node_type": "abbreviation",
            "expansion": node.expansion,
            "children": [_serialize_node(item, project_root) for item in node.children],
            "location": _serialize_location(node.location, project_root),
        }
    raise SerializationError(
        f"Cannot serialize unsupported AST node: {type(node).__name__}."
    )


def _deserialize_node(data: object, project_root: Path) -> object:
    if not isinstance(data, dict):
        raise SerializationError("AST nodes must be objects.")
    node_type = data.get("node_type")
    if node_type == "document":
        return Document(
            content=tuple(
                _content_unit(item, project_root) for item in _list(data, "content")
            )
        )
    if node_type == "content_unit":
        return _content_unit(data, project_root)
    if node_type == "section":
        return Section(
            heading=_heading(data.get("heading"), project_root),
            children=tuple(
                _block_or_section(item, project_root)
                for item in _list(data, "children")
            ),
        )
    if node_type == "heading":
        return Heading(
            level=_integer(data.get("level"), "level"),
            children=tuple(
                _inline(item, project_root) for item in _list(data, "children")
            ),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "paragraph":
        return Paragraph(
            children=tuple(
                _inline(item, project_root) for item in _list(data, "children")
            ),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "thematic_break":
        return ThematicBreak(location=_location(data.get("location"), project_root))
    if node_type == "epigraph":
        language = data.get("language")
        if language is not None and not isinstance(language, str):
            raise SerializationError("Epigraph language must be a string or null.")
        if language is not None and not is_valid_language_tag(language):
            raise SerializationError("Epigraph language must use BCP 47 syntax.")
        return Epigraph(
            children=tuple(
                _block(item, project_root) for item in _list(data, "children")
            ),
            language=language,
            attribution=_attribution(data.get("attribution")),
            source_location=_location(data.get("source_location"), project_root),
            translation=(
                _translation(data.get("translation"), project_root)
                if data.get("translation") is not None
                else None
            ),
        )
    if node_type == "epigraph_translation":
        return _translation(data, project_root)
    if node_type == "semantic_block":
        kind = _string(data.get("kind"), "kind")
        if kind not in {"inscription", "document", "letter", "notice"}:
            raise SerializationError("Unsupported semantic block kind.")
        language = data.get("language")
        if language is not None and (
            not isinstance(language, str) or not is_valid_language_tag(language)
        ):
            raise SerializationError("Semantic block language must use BCP 47 syntax.")
        preserve_lines = data.get("preserve_lines")
        if not isinstance(preserve_lines, bool):
            raise SerializationError("Semantic block preserve_lines must be a boolean.")
        children = (
            tuple(_line(item, project_root) for item in _list(data, "children"))
            if preserve_lines
            else tuple(_block(item, project_root) for item in _list(data, "children"))
        )
        return SemanticBlock(
            kind=kind,
            language=language,
            preserve_lines=preserve_lines,
            children=children,
            location=_location(data.get("location"), project_root),
        )
    if node_type == "verse":
        language = data.get("language")
        if language is not None and (
            not isinstance(language, str) or not is_valid_language_tag(language)
        ):
            raise SerializationError("Verse language must use BCP 47 syntax.")
        return Verse(
            stanzas=tuple(
                _stanza(item, project_root) for item in _list(data, "stanzas")
            ),
            language=language,
            location=_location(data.get("location"), project_root),
        )
    if node_type == "stanza":
        return Stanza(
            lines=tuple(_line(item, project_root) for item in _list(data, "lines")),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "line":
        return Line(
            children=tuple(
                _inline(item, project_root) for item in _list(data, "children")
            ),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "language_span":
        language = _string(data.get("language"), "language")
        if not is_valid_language_tag(language):
            raise SerializationError("Language span must use BCP 47 syntax.")
        return LanguageSpan(
            language=language,
            children=tuple(
                _inline(item, project_root) for item in _list(data, "children")
            ),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "abbreviation":
        expansion = _string(data.get("expansion"), "expansion")
        if not expansion.strip():
            raise SerializationError("Abbreviation expansion must not be empty.")
        return Abbreviation(
            expansion=expansion,
            children=tuple(
                _inline(item, project_root) for item in _list(data, "children")
            ),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "quotation":
        return Quotation(
            children=tuple(
                _block(item, project_root) for item in _list(data, "children")
            ),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "bullet_list":
        return BulletList(
            items=tuple(
                _list_item(item, project_root) for item in _list(data, "items")
            ),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "ordered_list":
        return OrderedList(
            start=_integer(data.get("start"), "start"),
            items=tuple(
                _list_item(item, project_root) for item in _list(data, "items")
            ),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "list_item":
        return ListItem(
            children=tuple(
                _block(item, project_root) for item in _list(data, "children")
            ),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "text":
        return Text(
            value=_string(data.get("value"), "value"),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "line_break":
        return LineBreak(location=_location(data.get("location"), project_root))
    if node_type == "emphasis":
        return Emphasis(
            children=tuple(
                _inline(item, project_root) for item in _list(data, "children")
            ),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "strong":
        return Strong(
            children=tuple(
                _inline(item, project_root) for item in _list(data, "children")
            ),
            location=_location(data.get("location"), project_root),
        )
    if node_type == "link":
        title = data.get("title")
        if title is not None and not isinstance(title, str):
            raise SerializationError("Link title must be a string or null.")
        return Link(
            destination=_string(data.get("destination"), "destination"),
            title=title,
            children=tuple(
                _inline(item, project_root) for item in _list(data, "children")
            ),
            location=_location(data.get("location"), project_root),
        )
    raise SerializationError(f"Unknown AST node type: {node_type!r}.")


def _content_unit(data: object, project_root: Path) -> ContentUnit:
    if not isinstance(data, dict) or data.get("node_type") != "content_unit":
        raise SerializationError("Expected a content_unit node.")
    heading_data = data.get("heading")
    subtitle_data = data.get("subtitle")
    number = data.get("number")
    title = data.get("title")
    if number is not None and not isinstance(number, int):
        raise SerializationError("Content unit number must be an integer or null.")
    if title is not None and not isinstance(title, str):
        raise SerializationError("Content unit title must be a string or null.")
    subtitle: tuple[Inline, ...] | None = (
        tuple(_inline(item, project_root) for item in _list_value(subtitle_data))
        if subtitle_data is not None
        else None
    )
    children: tuple[Block | Section, ...] = tuple(
        _block_or_section(item, project_root) for item in _list(data, "children")
    )
    return ContentUnit(
        unit_type=_string(data.get("unit_type"), "unit_type"),
        source_path=_relative_source_path(data.get("source_path"), project_root),
        heading=_heading(heading_data, project_root)
        if heading_data is not None
        else None,
        number=number,
        title=title,
        subtitle=subtitle,
        children=_remove_legacy_subtitle_paragraph(children, subtitle),
    )


def _remove_legacy_subtitle_paragraph(
    children: tuple[Block | Section, ...],
    subtitle: tuple[Inline, ...] | None,
) -> tuple[Block | Section, ...]:
    """Remove the subtitle paragraph written by pre-correction AST exports."""
    if not children or subtitle is None:
        return children
    first_child = children[0]
    if (
        isinstance(first_child, Paragraph)
        and len(first_child.children) == 1
        and isinstance(first_child.children[0], Emphasis)
        and first_child.children[0].children == subtitle
    ):
        return children[1:]
    return children


def _heading(data: object, project_root: Path) -> Heading:
    node = _deserialize_node(data, project_root)
    if not isinstance(node, Heading):
        raise SerializationError("Expected a heading node.")
    return node


def _translation(data: object, project_root: Path) -> EpigraphTranslation:
    if not isinstance(data, dict):
        raise SerializationError("Epigraph translation must be an object.")
    language = _string(data.get("language"), "language")
    if not is_valid_language_tag(language):
        raise SerializationError(
            "Epigraph translation language must use BCP 47 syntax."
        )
    return EpigraphTranslation(
        language=language,
        children=tuple(_block(item, project_root) for item in _list(data, "children")),
        source_location=_location(data.get("source_location"), project_root),
    )


def _block(data: object, project_root: Path) -> Block:
    node = _deserialize_node(data, project_root)
    if isinstance(
        node,
        (
            Heading,
            Paragraph,
            ThematicBreak,
            Epigraph,
            SemanticBlock,
            Verse,
            Quotation,
            BulletList,
            OrderedList,
        ),
    ):
        return node
    raise SerializationError("Expected a block node.")


def _block_or_section(data: object, project_root: Path) -> Block | Section:
    node = _deserialize_node(data, project_root)
    if isinstance(
        node,
        (
            Heading,
            Paragraph,
            ThematicBreak,
            Epigraph,
            SemanticBlock,
            Verse,
            Quotation,
            BulletList,
            OrderedList,
            Section,
        ),
    ):
        return node
    raise SerializationError("Expected a block or section node.")


def _inline(data: object, project_root: Path) -> Inline:
    node = _deserialize_node(data, project_root)
    if isinstance(
        node, (Text, LineBreak, Emphasis, Strong, Link, LanguageSpan, Abbreviation)
    ):
        return node
    raise SerializationError("Expected an inline node.")


def _list_item(data: object, project_root: Path) -> ListItem:
    node = _deserialize_node(data, project_root)
    if not isinstance(node, ListItem):
        raise SerializationError("Expected a list_item node.")
    return node


def _line(data: object, project_root: Path) -> Line:
    node = _deserialize_node(data, project_root)
    if not isinstance(node, Line):
        raise SerializationError("Expected a line node.")
    return node


def _stanza(data: object, project_root: Path) -> Stanza:
    node = _deserialize_node(data, project_root)
    if not isinstance(node, Stanza):
        raise SerializationError("Expected a stanza node.")
    return node


def _serialize_optional(node: object | None, project_root: Path) -> object | None:
    return _serialize_node(node, project_root) if node is not None else None


def _serialize_optional_nodes(
    nodes: tuple[object, ...] | None, project_root: Path
) -> list[dict[str, Any]] | None:
    return [_serialize_node(node, project_root) for node in nodes] if nodes else None


def _serialize_attribution(
    attribution: Attribution | None,
) -> dict[str, str | None] | None:
    if attribution is None:
        return None
    return {
        "author": attribution.author,
        "source": attribution.source,
        "location": attribution.location,
    }


def _attribution(data: object) -> Attribution | None:
    if data is None:
        return None
    if not isinstance(data, dict):
        raise SerializationError("Epigraph attribution must be an object or null.")
    expected_fields = {"author", "source", "location"}
    if set(data) != expected_fields:
        raise SerializationError("Epigraph attribution contains invalid fields.")
    values: dict[str, str | None] = {}
    for field in expected_fields:
        value = data[field]
        if value is not None and (not isinstance(value, str) or not value):
            raise SerializationError(
                f"Epigraph attribution {field} must be a non-empty string or null."
            )
        values[field] = value
    if all(value is None for value in values.values()):
        raise SerializationError("Epigraph attribution must contain a value.")
    return Attribution(
        author=values["author"],
        source=values["source"],
        location=values["location"],
    )


def _serialize_location(location: SourceLocation, project_root: Path) -> dict[str, Any]:
    return {
        "file": _relative_path(location.file, project_root),
        "line": location.line,
        "column": location.column,
    }


def _relative_path(path: Path, project_root: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(project_root).as_posix()
    except ValueError as error:
        raise SerializationError(
            f"Source path is outside the project root: {path}"
        ) from error


def _relative_source_path(value: object, project_root: Path) -> Path:
    value = _string(value, "source_path")
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise SerializationError("Serialized source path must be project-relative.")
    resolved = (project_root / path).resolve()
    if not resolved.is_relative_to(project_root):
        raise SerializationError("Serialized source path escapes the project root.")
    return resolved


def _location(data: object, project_root: Path) -> SourceLocation:
    if not isinstance(data, dict):
        raise SerializationError("Node location must be an object.")
    file_path = _relative_source_path(data.get("file"), project_root)
    column = data.get("column")
    if column is not None and not isinstance(column, int):
        raise SerializationError("Location column must be an integer or null.")
    return SourceLocation(
        file=file_path,
        line=_integer(data.get("line"), "line"),
        column=column,
    )


def _list(data: dict[str, Any], key: str) -> list[object]:
    return _list_value(data.get(key))


def _list_value(value: object) -> list[object]:
    if not isinstance(value, list):
        raise SerializationError("Expected a JSON array.")
    return value


def _string(value: object, field: str) -> str:
    if not isinstance(value, str):
        raise SerializationError(f"{field} must be a string.")
    return value


def _integer(value: object, field: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise SerializationError(f"{field} must be an integer.")
    return value
