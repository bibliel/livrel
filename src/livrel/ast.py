"""Typed semantic abstract syntax tree for Livrel documents."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SourceLocation:
    """A 1-based position in a source file."""

    file: Path
    line: int
    column: int | None = None


@dataclass(frozen=True)
class Text:
    """Plain inline text."""

    value: str
    location: SourceLocation


@dataclass(frozen=True)
class LineBreak:
    """An explicit Markdown hard line break."""

    location: SourceLocation


@dataclass(frozen=True)
class Emphasis:
    """Emphasized inline content."""

    children: tuple[Inline, ...]
    location: SourceLocation


@dataclass(frozen=True)
class Strong:
    """Strongly emphasized inline content."""

    children: tuple[Inline, ...]
    location: SourceLocation


@dataclass(frozen=True)
class Link:
    """A Markdown link."""

    destination: str
    title: str | None
    children: tuple[Inline, ...]
    location: SourceLocation


@dataclass(frozen=True)
class LanguageSpan:
    """Inline content explicitly annotated with a language."""

    language: str
    children: tuple[Inline, ...]
    location: SourceLocation


@dataclass(frozen=True)
class Abbreviation:
    """An explicitly annotated abbreviation and its expansion."""

    expansion: str
    children: tuple[Inline, ...]
    location: SourceLocation


type Inline = Text | LineBreak | Emphasis | Strong | Link | LanguageSpan | Abbreviation


@dataclass(frozen=True)
class Heading:
    """A heading with a CommonMark level."""

    level: int
    children: tuple[Inline, ...]
    location: SourceLocation


@dataclass(frozen=True)
class Paragraph:
    """A paragraph."""

    children: tuple[Inline, ...]
    location: SourceLocation


@dataclass(frozen=True)
class ThematicBreak:
    """A thematic break."""

    location: SourceLocation


@dataclass(frozen=True)
class Attribution:
    """Optional attribution metadata for an epigraph."""

    author: str | None = None
    source: str | None = None
    location: str | None = None


@dataclass(frozen=True)
class Epigraph:
    """A literary quotation presented as an epigraph."""

    children: tuple[Block, ...]
    language: str | None
    attribution: Attribution | None
    source_location: SourceLocation
    translation: EpigraphTranslation | None = None


@dataclass(frozen=True)
class EpigraphTranslation:
    """A language-identified translation attached to an epigraph."""

    language: str
    children: tuple[Block, ...]
    source_location: SourceLocation


@dataclass(frozen=True)
class Line:
    """A source line preserved by a semantic block."""

    children: tuple[Inline, ...]
    location: SourceLocation


@dataclass(frozen=True)
class SemanticBlock:
    """A generic literary block with a controlled semantic category."""

    kind: str
    language: str | None
    preserve_lines: bool
    children: tuple[Block | Line, ...]
    location: SourceLocation


@dataclass(frozen=True)
class Stanza:
    """A stanza made of explicitly preserved verse lines."""

    lines: tuple[Line, ...]
    location: SourceLocation


@dataclass(frozen=True)
class Verse:
    """A block of verse with one or more stanzas."""

    stanzas: tuple[Stanza, ...]
    language: str | None
    location: SourceLocation


@dataclass(frozen=True)
class Quotation:
    """A block quotation."""

    children: tuple[Block, ...]
    location: SourceLocation


@dataclass(frozen=True)
class ListItem:
    """A list item."""

    children: tuple[Block, ...]
    location: SourceLocation


@dataclass(frozen=True)
class BulletList:
    """An unordered list."""

    items: tuple[ListItem, ...]
    location: SourceLocation


@dataclass(frozen=True)
class OrderedList:
    """An ordered list, including its explicit starting number."""

    start: int
    items: tuple[ListItem, ...]
    location: SourceLocation


type Block = (
    Heading
    | Paragraph
    | ThematicBreak
    | Epigraph
    | SemanticBlock
    | Verse
    | Quotation
    | BulletList
    | OrderedList
)


@dataclass(frozen=True)
class Section:
    """A nested subdivision introduced by a level-two through level-six heading."""

    heading: Heading
    children: tuple[Block | Section, ...]


@dataclass(frozen=True)
class ContentUnit:
    """A manifest-declared source unit and its semantic content."""

    unit_type: str
    source_path: Path
    heading: Heading | None
    number: int | None
    title: str | None
    subtitle: tuple[Inline, ...] | None
    children: tuple[Block | Section, ...]


@dataclass(frozen=True)
class Document:
    """The semantic document assembled from manifest content units."""

    content: tuple[ContentUnit, ...]
