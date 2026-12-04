"""French thematic-break presentation."""

from __future__ import annotations

from importlib.resources import files
from typing import ClassVar

from livrel.editorial.rule import EditorialRule, RuleMetadata


class FrenchSeparatorLayout(EditorialRule):
    """Provide CSS composition for thematic breaks."""

    metadata: ClassVar[RuleMetadata] = RuleMetadata(
        id="FR-SEP-001",
        title="Thematic break composition",
        description="Composes thematic breaks for the Livrel reading presentation.",
    )

    def css(self, target: str) -> str:
        """Return HTML thematic-break presentation."""
        if target != "html":
            return ""
        return files(__package__).joinpath("separators.css").read_text(encoding="utf-8")
