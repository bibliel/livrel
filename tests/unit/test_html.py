from __future__ import annotations

from pathlib import Path

import pytest

from livrel.ast import (
    Attribution,
    ContentUnit,
    Document,
    Emphasis,
    Epigraph,
    EpigraphTranslation,
    LanguageSpan,
    Line,
    LineBreak,
    Paragraph,
    SourceLocation,
    Stanza,
    Text,
    Verse,
)
from livrel.document import build_document
from livrel.editorial.registry import get_profile
from livrel.html import render_document
from livrel.manifest import Manifest
from livrel.project import discover_project


def _location(tmp_path: Path, line: int = 1) -> SourceLocation:
    return SourceLocation(file=tmp_path / "text" / "chapter.md", line=line)


def _render(tmp_path: Path, epigraph: Epigraph) -> str:
    document = Document(
        content=(
            ContentUnit(
                unit_type="chapter",
                source_path=_location(tmp_path).file,
                heading=None,
                number=None,
                title=None,
                subtitle=None,
                children=(epigraph,),
            ),
        )
    )
    manifest = Manifest.model_validate(
        {
            "work": {"title": "Work", "author": "Author", "language": "en"},
            "edition": {},
            "content": [{"type": "chapter", "path": "text/chapter.md"}],
        }
    )
    return render_document(document, manifest)


def test_renders_epigraph_without_translation_and_optional_attribution(
    tmp_path: Path,
) -> None:
    location = _location(tmp_path)
    html = _render(
        tmp_path,
        Epigraph(
            children=(Paragraph((Text("Original.", location),), location),),
            language="grc",
            attribution=Attribution(author="Lucien"),
            source_location=location,
        ),
    )

    assert '<figure class="epigraph" lang="grc">' in html
    assert '<blockquote class="epigraph-original">' in html
    assert "<p>Original.</p>" in html
    assert "epigraph-translation" not in html
    assert (
        '<figcaption class="epigraph-attribution">'
        '<span class="epigraph-author">Lucien</span></figcaption>'
    ) in html


def test_renders_translated_epigraph_blocks_and_attribution_metadata(
    tmp_path: Path,
) -> None:
    location = _location(tmp_path)
    original = Paragraph(
        (
            Text("Ἴλεως, ", location),
            Emphasis((Text("ἦν", location),), location),
            LineBreak(location),
            LanguageSpan("la", (Text("sic", location),), location),
        ),
        location,
    )
    translation = EpigraphTranslation(
        language="fr",
        children=(
            Paragraph((Text("Première traduction.", location),), location),
            Paragraph((Text("Deuxième traduction.", location),), location),
            Verse(
                stanzas=(
                    Stanza(
                        lines=(
                            Line((Text("Premier vers", location),), location),
                            Line((Text("Second vers", location),), location),
                        ),
                        location=location,
                    ),
                ),
                language="fr",
                location=location,
            ),
        ),
        source_location=location,
    )
    html = _render(
        tmp_path,
        Epigraph(
            children=(original,),
            language="grc",
            attribution=Attribution(
                author="Lucien", source="Philopseudès", location="12"
            ),
            source_location=location,
            translation=translation,
        ),
    )

    assert '<blockquote class="epigraph-original">' in html
    assert '<blockquote class="epigraph-translation" lang="fr">' in html
    assert '<em>ἦν</em><br><span lang="la">sic</span>' in html
    assert "<p>Première traduction.</p>" in html
    assert "<p>Deuxième traduction.</p>" in html
    assert '<div class="verse" lang="fr">' in html
    assert '<span class="verse-line">Premier vers</span>' in html
    assert html.count("Ἴλεως") == 1
    assert (
        '<figcaption class="epigraph-attribution">'
        '<span class="epigraph-author">Lucien</span>, '
        "<cite>Philopseudès</cite>, "
        '<span class="epigraph-location">12</span></figcaption>'
    ) in html
    assert html == _render(
        tmp_path,
        Epigraph(
            children=(original,),
            language="grc",
            attribution=Attribution(
                author="Lucien", source="Philopseudès", location="12"
            ),
            source_location=location,
            translation=translation,
        ),
    )


def test_escapes_epigraph_original_translation_and_attribution(tmp_path: Path) -> None:
    location = _location(tmp_path)
    html = _render(
        tmp_path,
        Epigraph(
            children=(Paragraph((Text("<original>", location),), location),),
            language=None,
            attribution=Attribution(
                author="A & B", source="<source>", location='"p. 1"'
            ),
            source_location=location,
            translation=EpigraphTranslation(
                language="fr",
                children=(Paragraph((Text("<translation>", location),), location),),
                source_location=location,
            ),
        ),
    )

    assert "<p>&lt;original&gt;</p>" in html
    assert "<p>&lt;translation&gt;</p>" in html
    assert "A &amp; B" in html
    assert "&lt;source&gt;" in html
    assert '"p. 1"' not in html
    assert "&quot;p. 1&quot;" in html


def test_renders_venus_d_ille_epigraph_translation() -> None:
    project_directory = Path(__file__).parents[2] / "books" / "venus-d-ille"
    if not project_directory.is_dir():
        pytest.skip("The Venus d'Ille integration fixture is not available.")

    project = discover_project(project_directory)
    document = get_profile("livrel-fr").transform(build_document(project))
    html = render_document(document, project.load_manifest())

    assert '<blockquote class="epigraph-original" lang=' not in html
    assert '<figure class="epigraph" lang="grc">' in html
    assert '<blockquote class="epigraph-original">' in html
    assert '<blockquote class="epigraph-translation" lang="fr">' in html
    assert "«\u00a0" in html
    assert "\u00a0»" in html
