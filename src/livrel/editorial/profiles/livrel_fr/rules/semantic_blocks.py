"""French semantic-block presentation."""

from __future__ import annotations

from importlib.resources import files
from typing import ClassVar

from livrel.editorial.rule import EditorialRule, RuleMetadata


class FrenchSemanticBlockLayout(EditorialRule):
    """Provide CSS composition for semantic blocks and inscriptions."""

    metadata: ClassVar[RuleMetadata] = RuleMetadata(
        id="FR-BLK-001",
        title="Semantic block and inscription composition",
        description="Composes semantic blocks for the Livrel reading presentation.",
    )

    def css(self, target: str) -> str:
        """Return HTML semantic-block presentation."""
        if target != "html":
            return ""
        return (
            files(__package__)
            .joinpath("semantic_blocks.css")
            .read_text(encoding="utf-8")
        )
