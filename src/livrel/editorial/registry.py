"""Static registry of Livrel editorial profiles."""

from __future__ import annotations

from livrel.editorial.profile import EditorialProfile
from livrel.editorial.profiles.livrel_fr import PROFILE


class EditorialProfileError(ValueError):
    """Raised when an editorial profile is not available."""


_PROFILES: dict[str, EditorialProfile] = {PROFILE.name: PROFILE}


def get_profile(name: str) -> EditorialProfile:
    """Return a registered editorial profile by its stable name."""
    try:
        return _PROFILES[name]
    except KeyError as error:
        raise EditorialProfileError(f"Unknown editorial profile: {name}") from error
