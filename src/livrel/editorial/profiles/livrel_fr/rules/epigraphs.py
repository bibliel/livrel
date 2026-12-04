"""French epigraph presentation."""

from __future__ import annotations

from dataclasses import replace
from importlib.resources import files
from typing import ClassVar

from livrel.ast import (
    Block,
    BulletList,
    ContentUnit,
    Document,
    Epigraph,
    EpigraphTranslation,
    Heading,
    Line,
    ListItem,
    OrderedList,
    Paragraph,
    Quotation,
    Section,
    SemanticBlock,
    SourceLocation,
    Text,
    Verse,
)
from livrel.editorial.rule import EditorialRule, RuleMetadata

_OPENING_GUILLEMET = "«\u00a0"
_CLOSING_GUILLEMET = "\u00a0»"


class FrenchEpigraphQuotation(EditorialRule):
    """Enclose every epigraph translation with French guillemets."""

    metadata: ClassVar[RuleMetadata] = RuleMetadata(
        id="FR-EPG-001",
        title="Epigraph translation guillemets",
        description="Adds French guillemets and non-breaking spaces to translations.",
    )

    def transform(self, document: Document) -> Document:
        """Create an editorial document without mutating the canonical document."""
        content = tuple(_transform_content_unit(unit) for unit in document.content)
        if content == document.content:
            return document
        return replace(document, content=content)


def _transform_content_unit(unit: ContentUnit) -> ContentUnit:
    children = tuple(_transform_node(node) for node in unit.children)
    if children == unit.children:
        return unit
    return replace(unit, children=children)


def _transform_node(node: Block | Section) -> Block | Section:
    if isinstance(node, Section):
        children = tuple(_transform_node(child) for child in node.children)
        return node if children == node.children else replace(node, children=children)
    return _transform_block(node)


def _transform_block(block: Block) -> Block:
    if isinstance(block, Epigraph):
        children = tuple(_transform_block(child) for child in block.children)
        translation = (
            _transform_translation(block.translation)
            if block.translation is not None
            else None
        )
        if children == block.children and translation == block.translation:
            return block
        return replace(block, children=children, translation=translation)
    if isinstance(block, Quotation):
        children = tuple(_transform_block(child) for child in block.children)
        return (
            block if children == block.children else replace(block, children=children)
        )
    if isinstance(block, SemanticBlock):
        children = tuple(_transform_semantic_child(child) for child in block.children)
        return (
            block if children == block.children else replace(block, children=children)
        )
    if isinstance(block, (BulletList, OrderedList)):
        items = tuple(_transform_list_item(item) for item in block.items)
        return block if items == block.items else replace(block, items=items)
    return block


def _transform_semantic_child(child: Block | Line) -> Block | Line:
    return child if isinstance(child, Line) else _transform_block(child)


def _transform_list_item(item: ListItem) -> ListItem:
    children = tuple(_transform_block(child) for child in item.children)
    return item if children == item.children else replace(item, children=children)


def _transform_translation(translation: EpigraphTranslation) -> EpigraphTranslation:
    children = tuple(_transform_block(child) for child in translation.children)
    opening_children, inserted_opening = _insert_opening(
        children, translation.source_location
    )
    closing_children, inserted_closing = _insert_closing(
        opening_children, translation.source_location
    )
    if not inserted_opening or not inserted_closing:
        return (
            translation
            if children == translation.children
            else replace(translation, children=children)
        )
    return replace(translation, children=closing_children)


def _insert_opening(
    blocks: tuple[Block, ...], location: SourceLocation
) -> tuple[tuple[Block, ...], bool]:
    result = list(blocks)
    for index, block in enumerate(result):
        updated, inserted = _prepend_to_block(block, location)
        if inserted:
            result[index] = updated
            return tuple(result), True
    return blocks, False


def _insert_closing(
    blocks: tuple[Block, ...], location: SourceLocation
) -> tuple[tuple[Block, ...], bool]:
    result = list(blocks)
    for index in range(len(result) - 1, -1, -1):
        updated, inserted = _append_to_block(result[index], location)
        if inserted:
            result[index] = updated
            return tuple(result), True
    return blocks, False


def _prepend_to_block(block: Block, location: SourceLocation) -> tuple[Block, bool]:
    if isinstance(block, (Paragraph, Heading)):
        return replace(
            block, children=(Text(_OPENING_GUILLEMET, location), *block.children)
        ), True
    if isinstance(block, Verse):
        return _prepend_to_verse(block, location)
    if isinstance(block, Quotation):
        children, inserted = _insert_opening(block.children, location)
        return (replace(block, children=children), True) if inserted else (block, False)
    if isinstance(block, SemanticBlock):
        children, inserted = _prepend_to_semantic_children(block.children, location)
        return (replace(block, children=children), True) if inserted else (block, False)
    if isinstance(block, (BulletList, OrderedList)):
        for index, item in enumerate(block.items):
            children, inserted = _insert_opening(item.children, location)
            if inserted:
                items = list(block.items)
                items[index] = replace(item, children=children)
                return replace(block, items=tuple(items)), True
    return block, False


def _append_to_block(block: Block, location: SourceLocation) -> tuple[Block, bool]:
    if isinstance(block, (Paragraph, Heading)):
        return replace(
            block, children=(*block.children, Text(_CLOSING_GUILLEMET, location))
        ), True
    if isinstance(block, Verse):
        return _append_to_verse(block, location)
    if isinstance(block, Quotation):
        children, inserted = _insert_closing(block.children, location)
        return (replace(block, children=children), True) if inserted else (block, False)
    if isinstance(block, SemanticBlock):
        children, inserted = _append_to_semantic_children(block.children, location)
        return (replace(block, children=children), True) if inserted else (block, False)
    if isinstance(block, (BulletList, OrderedList)):
        for index in range(len(block.items) - 1, -1, -1):
            item = block.items[index]
            children, inserted = _insert_closing(item.children, location)
            if inserted:
                items = list(block.items)
                items[index] = replace(item, children=children)
                return replace(block, items=tuple(items)), True
    return block, False


def _prepend_to_verse(verse: Verse, location: SourceLocation) -> tuple[Verse, bool]:
    for stanza_index, stanza in enumerate(verse.stanzas):
        if not stanza.lines:
            continue
        stanzas = list(verse.stanzas)
        lines = list(stanza.lines)
        lines[0] = replace(
            lines[0], children=(Text(_OPENING_GUILLEMET, location), *lines[0].children)
        )
        stanzas[stanza_index] = replace(stanza, lines=tuple(lines))
        return replace(verse, stanzas=tuple(stanzas)), True
    return verse, False


def _append_to_verse(verse: Verse, location: SourceLocation) -> tuple[Verse, bool]:
    for stanza_index in range(len(verse.stanzas) - 1, -1, -1):
        stanza = verse.stanzas[stanza_index]
        if not stanza.lines:
            continue
        stanzas = list(verse.stanzas)
        lines = list(stanza.lines)
        lines[-1] = replace(
            lines[-1],
            children=(*lines[-1].children, Text(_CLOSING_GUILLEMET, location)),
        )
        stanzas[stanza_index] = replace(stanza, lines=tuple(lines))
        return replace(verse, stanzas=tuple(stanzas)), True
    return verse, False


def _prepend_to_semantic_children(
    children: tuple[Block | Line, ...], location: SourceLocation
) -> tuple[tuple[Block | Line, ...], bool]:
    result = list(children)
    for index, child in enumerate(result):
        if isinstance(child, Line):
            result[index] = replace(
                child, children=(Text(_OPENING_GUILLEMET, location), *child.children)
            )
            return tuple(result), True
        updated, inserted = _prepend_to_block(child, location)
        if inserted:
            result[index] = updated
            return tuple(result), True
    return children, False


def _append_to_semantic_children(
    children: tuple[Block | Line, ...], location: SourceLocation
) -> tuple[tuple[Block | Line, ...], bool]:
    result = list(children)
    for index in range(len(result) - 1, -1, -1):
        child = result[index]
        if isinstance(child, Line):
            result[index] = replace(
                child, children=(*child.children, Text(_CLOSING_GUILLEMET, location))
            )
            return tuple(result), True
        updated, inserted = _append_to_block(child, location)
        if inserted:
            result[index] = updated
            return tuple(result), True
    return children, False


class FrenchEpigraphLayout(EditorialRule):
    """Provide CSS composition for epigraphs and their attributions."""

    metadata: ClassVar[RuleMetadata] = RuleMetadata(
        id="FR-EPG-002",
        title="Epigraph composition",
        description="Composes translated and untranslated epigraphs for reading.",
    )

    def css(self, target: str) -> str:
        """Return HTML epigraph presentation."""
        if target != "html":
            return ""
        return files(__package__).joinpath("epigraphs.css").read_text(encoding="utf-8")
