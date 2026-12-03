"""Admin bootstrap commands. STUB: Team B (B1) replaces this file.

Contract other code relies on:

    bootstrap_admin_from_env() -> str | None
        Called once at app startup (main.py lifespan), after migrations and seeding.
        Must never raise and must be a no-op unless HOMELYNK_BOOTSTRAP_ADMIN_EMAIL
        is set. Returns a short log message when it did something, else None.
"""

from __future__ import annotations


def bootstrap_admin_from_env() -> str | None:
    return None
