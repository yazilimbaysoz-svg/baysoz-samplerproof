"""Version and attribution metadata for baysoz-samplerproof.

Baysöz Labs <baysozlabs@proton.me>
"""

from __future__ import annotations

__version__ = "1.0.0"
PROJECT = "baysoz-samplerproof"
AUTHOR = "Baysöz Labs"
AUTHOR_EMAIL = "baysozlabs@proton.me"
HOMEPAGE = "https://github.com/yazilimbaysoz-svg/baysoz-samplerproof"

ATTRIBUTION = f"{AUTHOR} <{AUTHOR_EMAIL}>"


def version_string() -> str:
    """Return the canonical one-line version banner used by ``--version``."""
    return f"{PROJECT} {__version__} — {ATTRIBUTION}"
