"""French block quotation presentation."""

from __future__ import annotations

from importlib.resources import files
from typing import ClassVar

from livrel.editorial.rule import EditorialRule, RuleMetadata


class FrenchQuotationLayout(EditorialRule):
    """Provide CSS composition for block quotations."""

    metadata: ClassVar[RuleMetadata] = RuleMetadata(
        id="FR-CIT-001",
        title="Block quotation composition",
        description="Composes block quotations for the Livrel reading presentation.",
    )

    def css(self, target: str) -> str:
        """Return HTML block quotation presentation."""
        if target != "html":
            return ""
        return files(__package__).joinpath("quotations.css").read_text(encoding="utf-8")
