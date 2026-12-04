"""French punctuation spacing without changing semantic inline structure."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from enum import Enum
from types import MappingProxyType
from typing import ClassVar

from livrel.ast import (
    Abbreviation,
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
    Link,
    ListItem,
    OrderedList,
    Paragraph,
    Quotation,
    Section,
    SemanticBlock,
    Strong,
    Text,
)
from livrel.editorial.rule import EditorialRule, RuleMetadata


class Spacing(str, Enum):  # noqa: UP042
    """Whitespace values used by the French punctuation table."""

    NONE = ""
    WORD = " "
    NBSP = "\u00a0"
    NARROW_NBSP = "\u202f"


_PUNCTUATION: Mapping[str, tuple[Spacing, Spacing]] = MappingProxyType(
    {
        ",": (Spacing.NONE, Spacing.WORD),
        ".": (Spacing.NONE, Spacing.WORD),
        ";": (Spacing.NARROW_NBSP, Spacing.WORD),
        "!": (Spacing.NARROW_NBSP, Spacing.WORD),
        "?": (Spacing.NARROW_NBSP, Spacing.WORD),
        ":": (Spacing.NBSP, Spacing.WORD),
        "–": (Spacing.WORD, Spacing.WORD),
        "«": (Spacing.WORD, Spacing.NBSP),
        "»": (Spacing.NBSP, Spacing.WORD),
        "(": (Spacing.WORD, Spacing.NONE),
        "[": (Spacing.WORD, Spacing.NONE),
        ")": (Spacing.NONE, Spacing.WORD),
        "]": (Spacing.NONE, Spacing.WORD),
    }
)
_URL = re.compile(r"(?:https?://|www\.)\S+")
_CLOSING = frozenset({",", ".", ";", "!", "?", ":", "»", ")", "]"})


class FrenchPunctuationSpacing(EditorialRule):
    """Normalize spaces around French punctuation in French prose."""

    metadata: ClassVar[RuleMetadata] = RuleMetadata(
        id="FR-PUN-001",
        title="French punctuation spacing",
        description="Normalizes French punctuation spaces in eligible prose.",
    )

    def transform(self, document: Document) -> Document:
        """Return a new document only when eligible prose has changed."""
        content = tuple(_content_unit(unit) for unit in document.content)
        return (
            document
            if content == document.content
            else replace(document, content=content)
        )


def _content_unit(unit: ContentUnit) -> ContentUnit:
    children = tuple(_node(child) for child in unit.children)
    return unit if children == unit.children else replace(unit, children=children)


def _is_french(language: str | None) -> bool:
    return (
        language is None
        or language.lower() == "fr"
        or language.lower().startswith("fr-")
    )


def _node(node: Block | Section) -> Block | Section:
    if isinstance(node, Section):
        children = tuple(_node(child) for child in node.children)
        return node if children == node.children else replace(node, children=children)
    return _block(node, french=True)


def _block(block: Block, french: bool) -> Block:
    if isinstance(block, (Paragraph, Heading)):
        children = _inlines(block.children, french)
        return (
            block if children == block.children else replace(block, children=children)
        )
    if isinstance(block, Quotation):
        children = tuple(_block(child, french) for child in block.children)
        return (
            block if children == block.children else replace(block, children=children)
        )
    if isinstance(block, Epigraph):
        original_french = french and _is_french(block.language)
        children = tuple(_block(child, original_french) for child in block.children)
        translation = (
            _translation(block.translation, french)
            if block.translation is not None
            else None
        )
        if children == block.children and translation == block.translation:
            return block
        return replace(block, children=children, translation=translation)
    if isinstance(block, (BulletList, OrderedList)):
        items = tuple(_list_item(item, french) for item in block.items)
        return block if items == block.items else replace(block, items=items)
    if isinstance(block, SemanticBlock):
        # Inscriptions and preserved-line blocks are non-prose source content.
        return block
    return block


def _translation(translation: EpigraphTranslation, french: bool) -> EpigraphTranslation:
    children = tuple(
        _block(child, french and _is_french(translation.language))
        for child in translation.children
    )
    return (
        translation
        if children == translation.children
        else replace(translation, children=children)
    )


def _list_item(item: ListItem, french: bool) -> ListItem:
    children = tuple(_block(child, french) for child in item.children)
    return item if children == item.children else replace(item, children=children)


def _inlines(nodes: tuple[Inline, ...], french: bool) -> tuple[Inline, ...]:
    transformed = tuple(_inline(node, french) for node in nodes)
    return _normalize_boundaries(transformed) if french else transformed


def _inline(node: Inline, french: bool) -> Inline:
    if isinstance(node, Text):
        return replace(node, value=_normalize_text(node.value)) if french else node
    if isinstance(node, (Emphasis, Strong)):
        children = _inlines(node.children, french)
        return node if children == node.children else replace(node, children=children)
    if isinstance(node, LanguageSpan):
        children = _inlines(node.children, french and _is_french(node.language))
        return node if children == node.children else replace(node, children=children)
    # Link destinations, abbreviations, and explicit hard breaks are protected.
    return node


def _normalize_text(value: str) -> str:
    """Normalize punctuation in non-URL slices of a text node."""
    parts: list[str] = []
    position = 0
    for match in _URL.finditer(value):
        parts.append(_normalize_plain_text(value[position : match.start()]))
        parts.append(match.group())
        position = match.end()
    parts.append(_normalize_plain_text(value[position:]))
    return "".join(parts)


def _normalize_plain_text(value: str) -> str:
    output: list[str] = []
    index = 0
    while index < len(value):
        character = value[index]
        if character not in _PUNCTUATION or _is_decimal_or_abbreviation(value, index):
            output.append(character)
            index += 1
            continue
        before, after = _PUNCTUATION[character]
        while output and output[-1].isspace():
            output.pop()
        previous = output[-1] if output else None
        if before and previous is not None and _needs_before_space(character, previous):
            output.append(before.value)
        output.append(character)
        next_index = index + 1
        while next_index < len(value) and value[next_index].isspace():
            next_index += 1
        following = value[next_index] if next_index < len(value) else None
        if after and following is not None and following not in _CLOSING:
            output.append(after.value)
        index = next_index
    return "".join(output)


def _is_decimal_or_abbreviation(value: str, index: int) -> bool:
    if value[index] != ".":
        return False
    before = value[index - 1] if index else ""
    after = value[index + 1] if index + 1 < len(value) else ""
    if before.isdigit() and after.isdigit():
        return True
    word = value[:index].rsplit(" ", maxsplit=1)[-1]
    return word.isalpha() and len(word) <= 3


def _needs_before_space(character: str, previous: str) -> bool:
    if character == "«":
        return previous not in {"(", "[", "«"}
    if character == "»":
        return True
    return previous not in _PUNCTUATION


def _normalize_boundaries(nodes: tuple[Inline, ...]) -> tuple[Inline, ...]:
    """Normalize punctuation spaces spanning adjacent semantic inline nodes."""
    result = list(nodes)
    for index in range(1, len(result)):
        previous = result[index - 1]
        current = result[index]
        if _protected(previous) or _protected(current):
            continue
        previous_character = _last_character(previous)
        current_character = _first_character(current)
        if previous_character is None or current_character is None:
            continue
        if current_character in _PUNCTUATION:
            before, _ = _PUNCTUATION[current_character]
            updated_previous = _trim_terminal_space(previous)
            prefix = (
                before.value
                if before and _needs_before_space(current_character, previous_character)
                else ""
            )
            result[index - 1] = updated_previous
            result[index] = _replace_initial_space(current, prefix)
        elif previous_character in _PUNCTUATION:
            _, after = _PUNCTUATION[previous_character]
            result[index - 1] = _trim_terminal_space(previous)
            prefix = after.value if after and current_character not in _CLOSING else ""
            result[index] = _replace_initial_space(current, prefix)
    return tuple(result)


def _protected(node: Inline) -> bool:
    return isinstance(node, (Abbreviation, Link)) or (
        isinstance(node, LanguageSpan) and not _is_french(node.language)
    )


def _first_character(node: Inline) -> str | None:
    if isinstance(node, Text):
        stripped = node.value.lstrip()
        return stripped[0] if stripped else None
    if isinstance(node, (Emphasis, Strong, LanguageSpan)):
        for child in node.children:
            character = _first_character(child)
            if character is not None:
                return character
    return None


def _last_character(node: Inline) -> str | None:
    if isinstance(node, Text):
        stripped = node.value.rstrip()
        return stripped[-1] if stripped else None
    if isinstance(node, (Emphasis, Strong, LanguageSpan)):
        for child in reversed(node.children):
            character = _last_character(child)
            if character is not None:
                return character
    return None


def _trim_terminal_space(node: Inline) -> Inline:
    if isinstance(node, Text):
        return replace(node, value=node.value.rstrip())
    if isinstance(node, (Emphasis, Strong, LanguageSpan)):
        children = list(node.children)
        for index in range(len(children) - 1, -1, -1):
            if _last_character(children[index]) is not None:
                children[index] = _trim_terminal_space(children[index])
                return replace(node, children=tuple(children))
    return node


def _replace_initial_space(node: Inline, prefix: str) -> Inline:
    if isinstance(node, Text):
        return replace(node, value=prefix + node.value.lstrip())
    if isinstance(node, (Emphasis, Strong, LanguageSpan)):
        children = list(node.children)
        for index, child in enumerate(children):
            if _first_character(child) is not None:
                children[index] = _replace_initial_space(child, prefix)
                return replace(node, children=tuple(children))
    return node


def punctuation_table() -> dict[str, tuple[Spacing, Spacing]]:
    """Return a copy of the immutable profile punctuation mapping."""
    return dict(_PUNCTUATION)
