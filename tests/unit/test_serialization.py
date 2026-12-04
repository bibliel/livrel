from __future__ import annotations

import json
from pathlib import Path

import pytest

from livrel.ast import (
    Attribution,
    Document,
    Epigraph,
    EpigraphTranslation,
    Paragraph,
    SourceLocation,
    Text,
)
from livrel.document import _build_content_unit
from livrel.markdown import parse_markdown
from livrel.serialization import (
    SerializationError,
    deserialize_document,
    serialize_document,
)


def test_serialization_round_trip_is_deterministic(tmp_path: Path) -> None:
    source_path = tmp_path / "text" / "chapter.md"
    source_path.parent.mkdir()
    blocks = parse_markdown("# Chapter 2\n\nA *small* paragraph.", source_path)
    document = Document(content=(_build_content_unit("chapter", source_path, blocks),))

    payload = serialize_document(document, tmp_path)

    assert payload == serialize_document(document, tmp_path)
    assert "text/chapter.md" in payload
    assert str(tmp_path) not in payload
    assert deserialize_document(payload, tmp_path) == document


def test_round_trip_preserves_a_subtitle_without_a_duplicate_paragraph(
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "text" / "chapter.md"
    source_path.parent.mkdir()
    blocks = parse_markdown("# Chapter 2\n\n*Subtitle*\n\nParagraph.", source_path)
    document = Document(content=(_build_content_unit("chapter", source_path, blocks),))

    restored = deserialize_document(serialize_document(document, tmp_path), tmp_path)

    unit = restored.content[0]
    assert unit.subtitle is not None
    assert len(unit.children) == 1
    assert isinstance(unit.children[0], Paragraph)


def test_round_trip_preserves_epigraph_attributes(tmp_path: Path) -> None:
    location = SourceLocation(file=tmp_path / "text" / "chapter.md", line=3)
    document = Document(
        content=(
            _build_content_unit(
                "chapter",
                location.file,
                (
                    Epigraph(
                        children=(Paragraph((Text("Ἴλεως", location),), location),),
                        language="grc",
                        attribution=Attribution(author="Lucien", source="Philopseudès"),
                        source_location=location,
                    ),
                ),
            ),
        )
    )

    restored = deserialize_document(serialize_document(document, tmp_path), tmp_path)

    epigraph = restored.content[0].children[0]
    assert isinstance(epigraph, Epigraph)
    assert epigraph.language == "grc"
    assert epigraph.attribution == Attribution(author="Lucien", source="Philopseudès")


def test_round_trip_preserves_parsed_epigraph_translation(tmp_path: Path) -> None:
    source_path = tmp_path / "text" / "chapter.md"
    source_path.parent.mkdir()
    blocks = parse_markdown(
        ':::: {.epigraph lang="la"}\nOriginal.\n'
        '::: {.translation lang="fr"}\nTranslated.\n:::\n::::',
        source_path,
    )
    document = Document(content=(_build_content_unit("chapter", source_path, blocks),))

    payload = serialize_document(document, tmp_path)
    restored = deserialize_document(payload, tmp_path)

    assert payload == serialize_document(document, tmp_path)
    epigraph = restored.content[0].children[0]
    assert isinstance(epigraph, Epigraph)
    assert isinstance(epigraph.translation, EpigraphTranslation)
    assert epigraph.translation.language == "fr"


def test_rejects_invalid_serialized_epigraph_attributes(tmp_path: Path) -> None:
    payload = json.dumps(
        {
            "schema_version": 1,
            "document": {
                "node_type": "document",
                "content": [
                    {
                        "node_type": "content_unit",
                        "unit_type": "chapter",
                        "source_path": "text/chapter.md",
                        "heading": None,
                        "number": None,
                        "title": None,
                        "subtitle": None,
                        "children": [
                            {
                                "node_type": "epigraph",
                                "children": [],
                                "language": "invalid!",
                                "attribution": {"unknown": "value"},
                                "source_location": {
                                    "file": "text/chapter.md",
                                    "line": 1,
                                    "column": None,
                                },
                            }
                        ],
                    }
                ],
            },
        }
    )

    with pytest.raises(SerializationError, match="BCP 47"):
        deserialize_document(payload, tmp_path)


def test_rejects_unknown_nodes_and_schema_versions(tmp_path: Path) -> None:
    unknown_node = json.dumps(
        {"schema_version": 1, "document": {"node_type": "unknown"}}
    )
    wrong_version = json.dumps(
        {"schema_version": 99, "document": {"node_type": "document", "content": []}}
    )

    with pytest.raises(SerializationError, match="Unknown AST node type"):
        deserialize_document(unknown_node, tmp_path)
    with pytest.raises(SerializationError, match="Unsupported AST schema version"):
        deserialize_document(wrong_version, tmp_path)
