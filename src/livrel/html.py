"""Semantic HTML5 rendering for Livrel documents."""
# ruff: noqa: E501

from __future__ import annotations

from html import escape
from importlib.resources import files

from livrel.ast import (
    Abbreviation,
    Block,
    BulletList,
    ContentUnit,
    Document,
    Emphasis,
    Epigraph,
    Heading,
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
    Stanza,
    Strong,
    Text,
    ThematicBreak,
    Verse,
)
from livrel.editorial.profile import EditorialProfile
from livrel.editorial.registry import get_profile
from livrel.manifest import Manifest


class HtmlRenderError(Exception):
    """Raised when an AST node cannot be rendered as HTML."""


def render_stylesheet(profile: EditorialProfile | None = None) -> str:
    """Assemble shared technical CSS followed by profile-specific CSS."""
    base = (
        files("livrel.resources.css").joinpath("base.css").read_text(encoding="utf-8")
    )
    profile = profile or get_profile("livrel-fr")
    return f"{base.rstrip()}\n\n{profile.stylesheet('html').rstrip()}\n"


def render_document(document: Document, manifest: Manifest) -> str:
    """Render a complete semantic HTML5 document."""
    language = escape(manifest.work.language, quote=True)
    title = escape(manifest.edition.title or manifest.work.title)
    author = escape(manifest.work.author, quote=True)
    body = "".join(_indent(_content_unit(unit), 2) for unit in document.content)
    return (
        "<!DOCTYPE html>\n"
        f'<html lang="{language}">\n<head>\n  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '  <link rel="stylesheet" href="style.css">\n'
        f'  <title>{title}</title>\n  <meta name="author" content="{author}">\n</head>\n'
        f"<body>\n  <main>\n{body}  </main>\n</body>\n</html>\n"
    )


def _content_unit(unit: ContentUnit) -> str:
    heading = _block(unit.heading) if unit.heading else ""
    subtitle = (
        f'<p class="subtitle">{_inline(unit.subtitle)}</p>' if unit.subtitle else ""
    )
    children = "".join(_indent(_node(item), 1) for item in unit.children)
    return (
        f'<article class="content-unit" data-unit-type="{escape(unit.unit_type, quote=True)}">\n'
        f"{_indent(heading + subtitle, 1)}{children}</article>\n"
    )


def _indent(html: str, level: int) -> str:
    """Indent structural renderer output without changing inline text."""
    prefix = "  " * level
    return "".join(f"{prefix}{line}\n" for line in html.splitlines() if line)


def _node(node: Block | Section) -> str:
    if isinstance(node, Section):
        return f"<section>{_block(node.heading)}{''.join(_node(child) for child in node.children)}</section>\n"
    return _block(node)


def _block(node: Block | Heading | None) -> str:
    if node is None:
        return ""
    if isinstance(node, Heading):
        return f"<h{node.level}>{_inline(node.children)}</h{node.level}>\n"
    if isinstance(node, Paragraph):
        return f"<p>{_inline(node.children)}</p>\n"
    if isinstance(node, ThematicBreak):
        return "<hr>\n"
    if isinstance(node, Quotation):
        return f"<blockquote>\n{_indent(''.join(_block(child) for child in node.children), 1)}</blockquote>\n"
    if isinstance(node, BulletList):
        return f"<ul>{''.join(_item(item) for item in node.items)}</ul>\n"
    if isinstance(node, OrderedList):
        start = "" if node.start == 1 else f' start="{node.start}"'
        return f"<ol{start}>{''.join(_item(item) for item in node.items)}</ol>\n"
    if isinstance(node, Epigraph):
        language = (
            f' lang="{escape(node.language, quote=True)}"' if node.language else ""
        )
        content = "".join(_block(child) for child in node.children)
        translation = ""
        if node.translation is not None:
            translated_content = "".join(
                _block(child) for child in node.translation.children
            )
            translation = (
                f'  <blockquote class="epigraph-translation" '
                f'lang="{escape(node.translation.language, quote=True)}">\n'
                f"{_indent(translated_content, 2)}  </blockquote>\n"
            )
        attribution = _epigraph_attribution(node)
        return (
            f'<figure class="epigraph"{language}>\n'
            f'  <blockquote class="epigraph-original">\n'
            f"{_indent(content, 2)}  </blockquote>\n"
            f"{translation}{attribution}</figure>\n"
        )
    if isinstance(node, Verse):
        language = (
            f' lang="{escape(node.language, quote=True)}"' if node.language else ""
        )
        return f'<div class="verse"{language}>\n{_indent("".join(_stanza(s) for s in node.stanzas), 1)}</div>\n'
    if isinstance(node, SemanticBlock):
        language = (
            f' lang="{escape(node.language, quote=True)}"' if node.language else ""
        )
        content = "".join(
            _line(item) if isinstance(item, Line) else _block(item)
            for item in node.children
        )
        return f'<div class="semantic-block semantic-block--{escape(node.kind, quote=True)}"{language}>\n{_indent(content, 1)}</div>\n'
    raise HtmlRenderError(f"Unsupported AST node: {type(node).__name__}.")


def _epigraph_attribution(node: Epigraph) -> str:
    """Render present epigraph attribution fields with semantic markup."""
    attribution = node.attribution
    if attribution is None:
        return ""
    fields = []
    if attribution.author:
        fields.append(
            f'<span class="epigraph-author">{escape(attribution.author)}</span>'
        )
    if attribution.source:
        fields.append(f"<cite>{escape(attribution.source)}</cite>")
    if attribution.location:
        fields.append(
            f'<span class="epigraph-location">{escape(attribution.location)}</span>'
        )
    if not fields:
        return ""
    return (
        f'  <figcaption class="epigraph-attribution">{", ".join(fields)}</figcaption>\n'
    )


def _stanza(stanza: Stanza) -> str:
    return f'<div class="stanza">\n{_indent("".join(_line(line, "verse-line") for line in stanza.lines), 1)}</div>\n'


def _line(line: Line, css_class: str = "preserved-line") -> str:
    return f'<span class="{css_class}">{_inline(line.children)}</span>\n'


def _item(item: ListItem) -> str:
    return f"<li>{''.join(_block(child) for child in item.children)}</li>\n"


def _inline(nodes: tuple | None) -> str:
    if not nodes:
        return ""
    output = []
    for node in nodes:
        if isinstance(node, Text):
            output.append(escape(node.value))
        elif isinstance(node, LineBreak):
            output.append("<br>")
        elif isinstance(node, Emphasis):
            output.append(f"<em>{_inline(node.children)}</em>")
        elif isinstance(node, Strong):
            output.append(f"<strong>{_inline(node.children)}</strong>")
        elif isinstance(node, Link):
            output.append(
                f'<a href="{escape(node.destination, quote=True)}">{_inline(node.children)}</a>'
            )
        elif isinstance(node, LanguageSpan):
            output.append(
                f'<span lang="{escape(node.language, quote=True)}">{_inline(node.children)}</span>'
            )
        elif isinstance(node, Abbreviation):
            output.append(
                f'<abbr title="{escape(node.expansion, quote=True)}">{_inline(node.children)}</abbr>'
            )
        else:
            raise HtmlRenderError(f"Unsupported AST node: {type(node).__name__}.")
    return "".join(output)
