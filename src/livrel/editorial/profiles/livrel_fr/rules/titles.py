"""French title and heading presentation."""

from __future__ import annotations

from importlib.resources import files
from typing import ClassVar

from livrel.editorial.rule import EditorialRule, RuleMetadata


class FrenchTitleLayout(EditorialRule):
    """Provide CSS composition for titles and headings."""

    metadata: ClassVar[RuleMetadata] = RuleMetadata(
        id="FR-TIT-001",
        title="Title and heading composition",
        description="Composes headings for the Livrel reading presentation.",
    )

    def css(self, target: str) -> str:
        """Return HTML title presentation."""
        if target != "html":
            return ""
        return files(__package__).joinpath("titles.css").read_text(encoding="utf-8")
