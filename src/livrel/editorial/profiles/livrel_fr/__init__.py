"""The built-in French-oriented Livrel editorial profile."""

from __future__ import annotations

from importlib.resources import files

from livrel.editorial.profile import EditorialProfile
from livrel.editorial.profiles.livrel_fr.typography import transform

PROFILE = EditorialProfile(
    name="livrel-fr",
    transform=transform,
    stylesheet=files(__package__).joinpath("style.css").read_text(encoding="utf-8"),
)

__all__ = ["PROFILE", "transform"]
