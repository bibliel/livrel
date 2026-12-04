"""French verse and stanza presentation."""

from __future__ import annotations

from importlib.resources import files
from typing import ClassVar

from livrel.editorial.rule import EditorialRule, RuleMetadata


class FrenchVerseLayout(EditorialRule):
    """Provide CSS composition for verse and stanzas."""

    metadata: ClassVar[RuleMetadata] = RuleMetadata(
        id="FR-VER-001",
        title="Verse and stanza composition",
        description="Composes verse and stanzas for the Livrel reading presentation.",
    )

    def css(self, target: str) -> str:
        """Return HTML verse presentation."""
        if target != "html":
            return ""
        return files(__package__).joinpath("verse.css").read_text(encoding="utf-8")
