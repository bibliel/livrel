"""Immutable editorial profile definition."""

from __future__ import annotations

from dataclasses import dataclass

from livrel.ast import Document
from livrel.editorial.rule import EditorialRule, RuleMetadata


@dataclass(frozen=True)
class EditorialProfile:
    """An ordered, immutable collection of editorial rules."""

    name: str
    rules: tuple[EditorialRule, ...]
    static_stylesheet: str = ""

    def transform(self, document: Document) -> Document:
        """Apply the profile's rules in their declared order."""
        result = document
        for rule in self.rules:
            result = rule.transform(result)
        return result

    def stylesheet(self, target: str) -> str:
        """Assemble retained profile CSS and rule CSS for a rendering target."""
        parts = [self.static_stylesheet, *(rule.css(target) for rule in self.rules)]
        return "\n\n".join(part.strip() for part in parts if part.strip()) + "\n"

    @property
    def catalogue(self) -> tuple[RuleMetadata, ...]:
        """Return active rule metadata in execution order."""
        return tuple(rule.metadata for rule in self.rules)
