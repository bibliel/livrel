from __future__ import annotations

from pathlib import Path

import pytest

from livrel.ast import Document
from livrel.editorial.profiles.livrel_fr.typography import transform
from livrel.editorial.registry import EditorialProfileError, get_profile
from livrel.html import render_stylesheet


def test_resolves_livrel_fr_profile_and_identity_transform() -> None:
    profile = get_profile("livrel-fr")
    document = Document(content=())

    assert profile.name == "livrel-fr"
    assert profile.transform(document) is document
    assert transform(document) is document


def test_rejects_unknown_editorial_profile() -> None:
    with pytest.raises(EditorialProfileError, match="Unknown editorial profile"):
        get_profile("unknown")


def test_assembles_base_css_before_profile_css_outside_project_directory(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)

    stylesheet = render_stylesheet(get_profile("livrel-fr"))

    assert stylesheet.index("body {") < stylesheet.index(":root {")
    assert "main {" in stylesheet
    assert 'font-family: Georgia, "Times New Roman", serif;' in stylesheet
    assert stylesheet.count("@media print") == 2
