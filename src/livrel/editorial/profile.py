"""Immutable editorial profile definition."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from livrel.ast import Document


@dataclass(frozen=True)
class EditorialProfile:
    """A named document transformation and its presentation stylesheet."""

    name: str
    transform: Callable[[Document], Document]
    stylesheet: str
