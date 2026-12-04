"""Markdown file loading and conversion to Livrel semantic AST nodes."""

from __future__ import annotations

import re
import shlex
from pathlib import Path

from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.attrs.index import attrs_plugin
from mdit_py_plugins.container.index import container_plugin

from livrel.ast import (
    Abbreviation,
    Attribution,
    Block,
    BulletList,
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
    SemanticBlock,
    SourceLocation,
    Stanza,
    Strong,
    Text,
    ThematicBreak,
    Verse,
)

_CHAPTER_TITLE = re.compile(
    r"^(?:chapter|chapitre)\s+(\d+|[ivxlcdm]+)(?:\s*(?:—|–|-|:)\s*(.+))?$",
    re.IGNORECASE,
)
_HTML_COMMENT = re.compile(r"^\s*<!--(?:.|\n)*?-->\s*$", re.DOTALL)
_TABLE_SEPARATOR = re.compile(r"^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)*\|?\s*$")
_EPIGRAPH_INFO = re.compile(r"^\s*\{(?P<attributes>.*)\}\s*$")
_LANGUAGE_TAG = re.compile(
    r"^(?:[A-Za-z]{2,3}|[A-Za-z]{4}|[A-Za-z]{5,8})(?:-[A-Za-z0-9]{2,8})*$"
)


class MarkdownError(Exception):
    """Base exception for expected Markdown processing errors."""


class MarkdownConfigurationError(MarkdownError):
    """Raised when a source file cannot be loaded."""


class MarkdownValidationError(MarkdownError):
    """Raised when Markdown cannot be represented by the supported AST."""


def read_markdown(source_path: Path) -> str:
    """Read a Markdown source file as UTF-8."""
    try:
        return source_path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise MarkdownConfigurationError(
            f"Markdown file not found: {source_path}"
        ) from error
    except UnicodeDecodeError as error:
        raise MarkdownConfigurationError(
            f"Markdown file is not valid UTF-8: {source_path}"
        ) from error
    except OSError as error:
        raise MarkdownConfigurationError(
            f"Cannot read Markdown file: {source_path}"
        ) from error


def parse_markdown(markdown: str, source_path: Path) -> tuple[Block, ...]:
    """Parse Markdown text into supported semantic block nodes."""
    _validate_directive_fences(markdown, source_path)
    lines = markdown.splitlines()
    for line_number, line in enumerate(lines, start=1):
        previous_line = lines[line_number - 2] if line_number > 1 else ""
        if "|" in previous_line and _TABLE_SEPARATOR.fullmatch(line):
            raise MarkdownValidationError(
                f"{source_path}:{line_number}: tables are not supported"
            )
    tokens = _markdown_parser().parse(markdown)
    blocks, index = _parse_blocks(tokens, source_path, 0, None, source_lines=lines)
    if index != len(tokens):
        raise _unsupported(tokens[index], source_path)
    h1_count = sum(isinstance(block, Heading) and block.level == 1 for block in blocks)
    if h1_count > 1:
        raise MarkdownValidationError(
            f"{source_path}: a source file may contain at most one H1 heading"
        )
    return blocks


def _parse_blocks(
    tokens: list[Token],
    source_path: Path,
    index: int,
    closing_type: str | None,
    in_epigraph: bool = False,
    source_lines: list[str] | None = None,
    stop_types: frozenset[str] | None = None,
) -> tuple[tuple[Block, ...], int]:
    blocks: list[Block] = []
    while index < len(tokens):
        token = tokens[index]
        if token.type == closing_type:
            return tuple(blocks), index + 1
        if stop_types is not None and token.type in stop_types:
            return tuple(blocks), index
        if token.type.endswith("_close"):
            raise _unsupported(token, source_path)
        if token.type == "paragraph_open":
            inline = _expect(tokens, index + 1, "inline", source_path)
            _expect(tokens, index + 2, "paragraph_close", source_path)
            blocks.append(
                Paragraph(
                    children=_parse_inline(inline, source_path),
                    location=_location(token, source_path),
                )
            )
            index += 3
        elif token.type == "heading_open":
            inline = _expect(tokens, index + 1, "inline", source_path)
            _expect(tokens, index + 2, "heading_close", source_path)
            blocks.append(
                Heading(
                    level=int(token.tag[1]),
                    children=_parse_inline(inline, source_path),
                    location=_location(token, source_path),
                )
            )
            index += 3
        elif token.type == "hr":
            blocks.append(ThematicBreak(location=_location(token, source_path)))
            index += 1
        elif token.type == "blockquote_open":
            children, index = _parse_blocks(
                tokens,
                source_path,
                index + 1,
                "blockquote_close",
                source_lines=source_lines,
            )
            blocks.append(
                Quotation(children=children, location=_location(token, source_path))
            )
        elif token.type in {"bullet_list_open", "ordered_list_open"}:
            block, index = _parse_list(tokens, source_path, index, source_lines)
            blocks.append(block)
        elif token.type == "container_epigraph_open":
            if in_epigraph:
                raise MarkdownValidationError(
                    f"{source_path}:{_line(token)}: "
                    "epigraph directives cannot be nested"
                )
            language, attribution = _parse_epigraph_attributes(
                token.info, source_path, _line(token)
            )
            children, translation, index = _parse_epigraph_content(
                tokens,
                source_path,
                index + 1,
                source_lines,
            )
            blocks.append(
                Epigraph(
                    children=children,
                    language=language,
                    attribution=attribution,
                    source_location=_location(token, source_path),
                    translation=translation,
                )
            )
        elif token.type == "container_translation_open":
            raise MarkdownValidationError(
                f"{source_path}:{_line(token)}: "
                "translation directives are only supported directly inside epigraphs"
            )
        elif token.type == "container_block_open":
            if in_epigraph:
                raise MarkdownValidationError(
                    f"{source_path}:{_line(token)}: semantic blocks cannot be nested"
                )
            kind, language, preserve_lines = _parse_block_attributes(
                token.info, source_path, _line(token)
            )
            children, index = _parse_blocks(
                tokens,
                source_path,
                index + 1,
                "container_block_close",
                source_lines=source_lines,
            )
            if not children:
                raise MarkdownValidationError(
                    f"{source_path}:{_line(token)}: semantic blocks cannot be empty"
                )
            if preserve_lines:
                if source_lines is None:
                    raise MarkdownValidationError(
                        f"{source_path}:{_line(token)}: cannot preserve source lines"
                    )
                children = _preserved_lines(token, source_lines, source_path)
            blocks.append(
                SemanticBlock(
                    kind=kind,
                    language=language,
                    preserve_lines=preserve_lines,
                    children=children,
                    location=_location(token, source_path),
                )
            )
        elif token.type == "container_verse_open":
            language = _parse_verse_attributes(token.info, source_path, _line(token))
            children, index = _parse_blocks(
                tokens,
                source_path,
                index + 1,
                "container_verse_close",
                source_lines=source_lines,
            )
            if not children or source_lines is None:
                raise MarkdownValidationError(
                    f"{source_path}:{_line(token)}: verse directives cannot be empty"
                )
            lines = _preserved_lines(token, source_lines, source_path)
            blocks.append(
                Verse(
                    stanzas=_stanzas(lines),
                    language=language,
                    location=_location(token, source_path),
                )
            )
        elif token.type == "html_block" and _HTML_COMMENT.fullmatch(token.content):
            index += 1
        elif token.type == "html_block":
            raise MarkdownValidationError(
                f"{source_path}:{_line(token)}: raw HTML is not supported"
            )
        else:
            raise _unsupported(token, source_path)
    if closing_type is not None:
        raise MarkdownValidationError(f"{source_path}: unclosed Markdown structure")
    return tuple(blocks), index


def _parse_epigraph_content(
    tokens: list[Token],
    source_path: Path,
    index: int,
    source_lines: list[str] | None,
) -> tuple[tuple[Block, ...], EpigraphTranslation | None, int]:
    """Parse original and optional translated content of an epigraph."""
    children, index = _parse_blocks(
        tokens,
        source_path,
        index,
        "container_epigraph_close",
        in_epigraph=True,
        source_lines=source_lines,
        stop_types=frozenset({"container_translation_open"}),
    )
    if not children:
        raise MarkdownValidationError(
            f"{source_path}:{_line(tokens[index]) if index < len(tokens) else 1}: "
            "epigraph directives cannot be empty"
        )
    if index == len(tokens) or tokens[index - 1].type == "container_epigraph_close":
        return children, None, index

    translation_token = tokens[index]
    language = _parse_translation_attributes(
        translation_token.info, source_path, _line(translation_token)
    )
    translated_children, index = _parse_blocks(
        tokens,
        source_path,
        index + 1,
        "container_translation_close",
        in_epigraph=True,
        source_lines=source_lines,
    )
    if not translated_children:
        raise MarkdownValidationError(
            f"{source_path}:{_line(translation_token)}: "
            "translation directives cannot be empty"
        )
    translation = EpigraphTranslation(
        language=language,
        children=translated_children,
        source_location=_location(translation_token, source_path),
    )

    remaining_start = index
    remaining, index = _parse_blocks(
        tokens,
        source_path,
        index,
        "container_epigraph_close",
        in_epigraph=True,
        source_lines=source_lines,
        stop_types=frozenset({"container_translation_open"}),
    )
    if remaining:
        raise MarkdownValidationError(
            f"{source_path}:{_line(tokens[remaining_start])}: "
            "epigraph original content cannot follow a translation"
        )
    if index == len(tokens) or tokens[index - 1].type == "container_epigraph_close":
        return children, translation, index
    raise MarkdownValidationError(
        f"{source_path}:{_line(tokens[index])}: "
        "epigraph directives cannot contain multiple translations"
    )


def _parse_list(
    tokens: list[Token], source_path: Path, index: int, source_lines: list[str] | None
) -> tuple[BulletList | OrderedList, int]:
    opening = tokens[index]
    closing_type = opening.type.replace("_open", "_close")
    items: list[ListItem] = []
    index += 1
    while index < len(tokens) and tokens[index].type != closing_type:
        item_opening = _expect(tokens, index, "list_item_open", source_path)
        children, index = _parse_blocks(
            tokens, source_path, index + 1, "list_item_close", source_lines=source_lines
        )
        items.append(
            ListItem(children=children, location=_location(item_opening, source_path))
        )
    if index == len(tokens):
        raise MarkdownValidationError(f"{source_path}: unclosed list")
    index += 1
    location = _location(opening, source_path)
    if opening.type == "bullet_list_open":
        return BulletList(items=tuple(items), location=location), index
    start = opening.attrGet("start")
    return OrderedList(
        start=int(start) if start is not None else 1,
        items=tuple(items),
        location=location,
    ), index


def _parse_inline(token: Token, source_path: Path) -> tuple[Inline, ...]:
    children = token.children or []
    return _parse_inline_range(children, source_path, 0, None, _line(token))[0]


def _parse_inline_range(
    tokens: list[Token],
    source_path: Path,
    index: int,
    closing_type: str | None,
    fallback_line: int,
) -> tuple[tuple[Inline, ...], int]:
    nodes: list[Inline] = []
    while index < len(tokens):
        token = tokens[index]
        if token.type == closing_type:
            return tuple(nodes), index + 1
        location = _location(token, source_path, fallback_line)
        if token.type == "text":
            nodes.append(Text(value=token.content, location=location))
            index += 1
        elif token.type == "softbreak":
            nodes.append(Text(value=" ", location=location))
            index += 1
        elif token.type == "hardbreak":
            nodes.append(LineBreak(location=location))
            index += 1
        elif token.type in {"em_open", "strong_open", "link_open"}:
            closing = token.type.replace("_open", "_close")
            nested, index = _parse_inline_range(
                tokens, source_path, index + 1, closing, fallback_line
            )
            if token.type == "em_open":
                nodes.append(Emphasis(children=nested, location=location))
            elif token.type == "strong_open":
                nodes.append(Strong(children=nested, location=location))
            else:
                destination_value = token.attrGet("href")
                title_value = token.attrGet("title")
                nodes.append(
                    Link(
                        destination=(
                            destination_value
                            if isinstance(destination_value, str)
                            else ""
                        ),
                        title=title_value if isinstance(title_value, str) else None,
                        children=nested,
                        location=location,
                    )
                )
        elif token.type == "span_open":
            nested, index = _parse_inline_range(
                tokens, source_path, index + 1, "span_close", fallback_line
            )
            language_value = token.attrGet("lang")
            abbreviation_value = token.attrGet("abbr")
            if isinstance(abbreviation_value, str):
                if not abbreviation_value.strip() or not nested:
                    raise MarkdownValidationError(
                        f"{source_path}:{fallback_line}: "
                        "invalid abbreviation annotation"
                    )
                nodes.append(
                    Abbreviation(
                        expansion=abbreviation_value,
                        children=nested,
                        location=location,
                    )
                )
            elif not isinstance(language_value, str) or not is_valid_language_tag(
                language_value
            ):
                raise MarkdownValidationError(
                    f"{source_path}:{fallback_line}: invalid inline language annotation"
                )
            else:
                nodes.append(
                    LanguageSpan(
                        language=language_value, children=nested, location=location
                    )
                )
        elif token.type == "html_inline" and _HTML_COMMENT.fullmatch(token.content):
            index += 1
        elif token.type == "html_inline":
            raise MarkdownValidationError(
                f"{source_path}:{_line(token)}: raw HTML is not supported"
            )
        else:
            raise _unsupported(token, source_path)
    if closing_type is not None:
        raise MarkdownValidationError(f"{source_path}: unclosed inline structure")
    return tuple(nodes), index


def heading_metadata(heading: Heading) -> tuple[int | None, str | None]:
    """Extract a chapter number and title without guessing ambiguous headings."""
    text = inline_text(heading.children).strip()
    match = _CHAPTER_TITLE.fullmatch(text)
    if match is None:
        return None, text or None
    number = _parse_number(match.group(1))
    if number is None:
        return None, text
    subtitle = match.group(2)
    return number, subtitle.strip() if subtitle else None


def inline_text(children: tuple[Inline, ...]) -> str:
    """Return plain text from inline nodes for metadata extraction."""
    text_parts: list[str] = []
    for child in children:
        if isinstance(child, Text):
            text_parts.append(child.value)
        elif isinstance(child, (Emphasis, Strong, Link)):
            text_parts.append(inline_text(child.children))
    return "".join(text_parts)


def _parse_number(value: str) -> int | None:
    if value.isdigit():
        return int(value)
    roman_values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    result = 0
    previous = 0
    for character in reversed(value.upper()):
        current = roman_values.get(character)
        if current is None:
            return None
        if current < previous:
            result -= current
        else:
            result += current
            previous = current
    return result if _to_roman(result) == value.upper() else None


def _to_roman(number: int) -> str:
    values = (
        (1000, "M"),
        (900, "CM"),
        (500, "D"),
        (400, "CD"),
        (100, "C"),
        (90, "XC"),
        (50, "L"),
        (40, "XL"),
        (10, "X"),
        (9, "IX"),
        (5, "V"),
        (4, "IV"),
        (1, "I"),
    )
    result = ""
    for value, symbol in values:
        count, number = divmod(number, value)
        result += symbol * count
    return result


def _markdown_parser() -> MarkdownIt:
    """Create the CommonMark parser configured for Livrel directives."""
    parser = MarkdownIt("commonmark", {"html": True})
    container_plugin(
        parser,
        "epigraph",
        validate=lambda parameters, _markup: parameters.lstrip().startswith(
            "{.epigraph"
        ),
    )
    container_plugin(
        parser,
        "translation",
        validate=lambda parameters, _markup: parameters.lstrip().startswith(
            "{.translation"
        ),
    )
    container_plugin(
        parser,
        "block",
        validate=lambda parameters, _markup: parameters.lstrip().startswith("{.block"),
    )
    container_plugin(
        parser,
        "verse",
        validate=lambda parameters, _markup: parameters.lstrip().startswith("{.verse"),
    )
    attrs_plugin(parser, spans=True, allowed=("lang", "abbr"))
    return parser


def _validate_directive_fences(markdown: str, source_path: Path) -> None:
    """Reject semantic directive opening fences without matching closures."""
    openings: list[tuple[int, int, str]] = []
    for line_number, line in enumerate(markdown.splitlines(), start=1):
        stripped = line.lstrip()
        match = re.fullmatch(r"(:{3,})(?:\s*(.*))?", stripped)
        if match is None:
            continue
        fence_length = len(match.group(1))
        remainder = (match.group(2) or "").strip()
        if remainder.startswith("{.epigraph"):
            openings.append((line_number, fence_length, "epigraph"))
        elif remainder.startswith("{.translation"):
            openings.append((line_number, fence_length, "translation"))
        elif remainder.startswith("{.block"):
            openings.append((line_number, fence_length, "semantic block"))
        elif remainder.startswith("{.verse"):
            openings.append((line_number, fence_length, "verse"))
        elif not remainder and openings and fence_length >= openings[-1][1]:
            openings.pop()
    if openings:
        raise MarkdownValidationError(
            f"{source_path}:{openings[-1][0]}: "
            f"{openings[-1][2]} directive is not closed"
        )


def _parse_epigraph_attributes(
    info: str, source_path: Path, line: int
) -> tuple[str | None, Attribution | None]:
    """Parse and validate the attributes attached to an epigraph directive."""
    match = _EPIGRAPH_INFO.fullmatch(info)
    if match is None:
        raise MarkdownValidationError(
            f"{source_path}:{line}: malformed epigraph directive attributes"
        )
    try:
        attributes = shlex.split(match.group("attributes"))
    except ValueError as error:
        raise MarkdownValidationError(
            f"{source_path}:{line}: malformed epigraph directive attributes"
        ) from error
    values: dict[str, str] = {}
    found_epigraph_class = False
    for attribute in attributes:
        if attribute == ".epigraph":
            if found_epigraph_class:
                raise MarkdownValidationError(
                    f"{source_path}:{line}: duplicate epigraph class"
                )
            found_epigraph_class = True
            continue
        if "=" not in attribute:
            raise MarkdownValidationError(
                f"{source_path}:{line}: malformed epigraph attribute"
            )
        name, value = attribute.split("=", maxsplit=1)
        if name not in {"lang", "author", "source", "location"}:
            raise MarkdownValidationError(
                f"{source_path}:{line}: unsupported epigraph attribute: {name}"
            )
        if not value or name in values:
            raise MarkdownValidationError(
                f"{source_path}:{line}: malformed epigraph attribute: {name}"
            )
        values[name] = value
    if not found_epigraph_class:
        raise MarkdownValidationError(
            f"{source_path}:{line}: epigraph class is required"
        )
    language = values.get("lang")
    if language is not None and not is_valid_language_tag(language):
        raise MarkdownValidationError(
            f"{source_path}:{line}: invalid BCP 47 language tag: {language}"
        )
    attribution = Attribution(
        author=values.get("author"),
        source=values.get("source"),
        location=values.get("location"),
    )
    return (
        language,
        attribution
        if any((attribution.author, attribution.source, attribution.location))
        else None,
    )


def _parse_translation_attributes(info: str, source_path: Path, line: int) -> str:
    """Parse and validate the attributes attached to a translation directive."""
    match = _EPIGRAPH_INFO.fullmatch(info)
    if match is None:
        raise MarkdownValidationError(
            f"{source_path}:{line}: malformed translation directive attributes"
        )
    try:
        attributes = shlex.split(match.group("attributes"))
    except ValueError as error:
        raise MarkdownValidationError(
            f"{source_path}:{line}: malformed translation directive attributes"
        ) from error
    values: dict[str, str] = {}
    found_translation_class = False
    for attribute in attributes:
        if attribute == ".translation":
            if found_translation_class:
                raise MarkdownValidationError(
                    f"{source_path}:{line}: duplicate translation class"
                )
            found_translation_class = True
            continue
        if "=" not in attribute:
            raise MarkdownValidationError(
                f"{source_path}:{line}: malformed translation attribute"
            )
        name, value = attribute.split("=", maxsplit=1)
        if name != "lang" or not value or name in values:
            raise MarkdownValidationError(
                f"{source_path}:{line}: invalid translation attribute: {name}"
            )
        values[name] = value
    if not found_translation_class:
        raise MarkdownValidationError(
            f"{source_path}:{line}: translation class is required"
        )
    language = values.get("lang")
    if language is None:
        raise MarkdownValidationError(
            f"{source_path}:{line}: translation directives require a lang attribute"
        )
    if not is_valid_language_tag(language):
        raise MarkdownValidationError(
            f"{source_path}:{line}: invalid BCP 47 language tag: {language}"
        )
    return language


def _parse_block_attributes(
    info: str, source_path: Path, line: int
) -> tuple[str, str | None, bool]:
    """Parse and validate attributes for a generic semantic block."""
    match = _EPIGRAPH_INFO.fullmatch(info)
    if match is None:
        raise MarkdownValidationError(
            f"{source_path}:{line}: malformed semantic block attributes"
        )
    try:
        attributes = shlex.split(match.group("attributes"))
    except ValueError as error:
        raise MarkdownValidationError(
            f"{source_path}:{line}: malformed semantic block attributes"
        ) from error
    values: dict[str, str] = {}
    found_block_class = False
    preserve_lines = False
    for attribute in attributes:
        if attribute == ".block":
            found_block_class = True
        elif attribute == "preserve-lines":
            preserve_lines = True
        elif "=" in attribute:
            name, value = attribute.split("=", maxsplit=1)
            if name not in {"kind", "lang"} or not value or name in values:
                raise MarkdownValidationError(
                    f"{source_path}:{line}: invalid semantic block attribute: {name}"
                )
            values[name] = value
        else:
            raise MarkdownValidationError(
                f"{source_path}:{line}: invalid semantic block attribute"
            )
    if not found_block_class or "kind" not in values:
        raise MarkdownValidationError(
            f"{source_path}:{line}: semantic blocks require a kind attribute"
        )
    if values["kind"] not in {"inscription", "document", "letter", "notice"}:
        raise MarkdownValidationError(
            f"{source_path}:{line}: unsupported semantic block kind: {values['kind']}"
        )
    language = values.get("lang")
    if language is not None and not is_valid_language_tag(language):
        raise MarkdownValidationError(
            f"{source_path}:{line}: invalid BCP 47 language tag: {language}"
        )
    return values["kind"], language, preserve_lines


def _parse_verse_attributes(info: str, source_path: Path, line: int) -> str | None:
    """Parse optional language metadata for a verse directive."""
    match = _EPIGRAPH_INFO.fullmatch(info)
    if match is None:
        raise MarkdownValidationError(
            f"{source_path}:{line}: malformed verse directive"
        )
    attributes = shlex.split(match.group("attributes"))
    values = [item for item in attributes if item != ".verse"]
    if any(not item.startswith("lang=") for item in values) or len(values) > 1:
        raise MarkdownValidationError(f"{source_path}:{line}: invalid verse attribute")
    language = values[0].split("=", 1)[1] if values else None
    if language is not None and not is_valid_language_tag(language):
        raise MarkdownValidationError(
            f"{source_path}:{line}: invalid BCP 47 language tag: {language}"
        )
    return language


def _stanzas(lines: tuple[Line, ...]) -> tuple[Stanza, ...]:
    """Group preserved lines into stanzas separated by blank lines."""
    stanzas: list[Stanza] = []
    current: list[Line] = []
    for line in lines:
        if not line.children:
            if current:
                stanzas.append(
                    Stanza(lines=tuple(current), location=current[0].location)
                )
                current = []
        else:
            current.append(line)
    if current:
        stanzas.append(Stanza(lines=tuple(current), location=current[0].location))
    return tuple(stanzas)


def _preserved_lines(
    token: Token, source_lines: list[str], source_path: Path
) -> tuple[Line, ...]:
    """Create inline-aware line nodes from a preserve-lines directive."""
    start, end = token.map or [0, 0]
    lines: list[Line] = []
    for index, value in enumerate(source_lines[start + 1 : end], start=start + 2):
        inline = _markdown_parser().parseInline(value)[0]
        inline.map = [index - 1, index]
        lines.append(
            Line(
                children=_parse_inline(inline, source_path),
                location=SourceLocation(file=source_path, line=index),
            )
        )
    return tuple(lines)


def is_valid_language_tag(value: str) -> bool:
    """Return whether a language tag uses the supported BCP 47 syntax."""
    return _LANGUAGE_TAG.fullmatch(value) is not None


def _expect(tokens: list[Token], index: int, expected: str, source_path: Path) -> Token:
    if index >= len(tokens) or tokens[index].type != expected:
        if index >= len(tokens):
            raise MarkdownValidationError(f"{source_path}: expected {expected}")
        raise _unsupported(tokens[index], source_path)
    return tokens[index]


def _location(
    token: Token, source_path: Path, fallback_line: int = 1
) -> SourceLocation:
    return SourceLocation(file=source_path, line=_line(token, fallback_line))


def _line(token: Token, fallback_line: int = 1) -> int:
    return token.map[0] + 1 if token.map else fallback_line


def _unsupported(token: Token, source_path: Path) -> MarkdownValidationError:
    return MarkdownValidationError(
        f"{source_path}:{_line(token)}: unsupported Markdown construct: {token.type}"
    )
