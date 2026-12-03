from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def valid_manifest_text() -> str:
    return """\
work:
  title: "Twenty Thousand Leagues Under the Seas"
  author: "Jules Verne"
  language: fr
  first_published: 1870
edition:
  title: "Twenty Thousand Leagues Under the Seas"
  publisher: "Example Publisher"
  publication_date: "2026-12-03"
  source:
    description: "Reference edition"
    publication_date: 1871
content:
  - type: chapter
    path: text/chapter-01.md
"""


@pytest.fixture
def project_directory(tmp_path: Path, valid_manifest_text: str) -> Path:
    (tmp_path / "edition.yaml").write_text(valid_manifest_text, encoding="utf-8")
    text_directory = tmp_path / "text"
    text_directory.mkdir()
    (text_directory / "chapter-01.md").write_text("# Chapter 1\n", encoding="utf-8")
    return tmp_path
