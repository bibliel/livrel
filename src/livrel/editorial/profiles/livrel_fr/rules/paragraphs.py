"""French prose paragraph presentation."""

from __future__ import annotations

from importlib.resources import files
from typing import ClassVar

from livrel.editorial.rule import EditorialRule, RuleMetadata


class FrenchParagraphIndent(EditorialRule):
    """Apply consistent first-line indentation to literary prose."""

    metadata: ClassVar[RuleMetadata] = RuleMetadata(
        id="FR-PAR-001",
        title="Paragraph indentation",
        description="Indents every main-body prose paragraph by 1.5em.",
    )

    def css(self, target: str) -> str:
        """Return HTML paragraph presentation."""
        if target != "html":
            return ""
        return files(__package__).joinpath("paragraphs.css").read_text(encoding="utf-8")
