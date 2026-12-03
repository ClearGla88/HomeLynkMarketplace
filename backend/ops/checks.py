"""Launch checks for the live services. STUB: Team C (C1) replaces this file.

Contract the admin API (routers/admin.py) and the frontend rely on:

    CHECKS: list[dict]
        One entry per check, in display order. Keys:
            name          "email" | "sms" | "stripe" | "s3"
            label         short title, e.g. "Email (SMTP)"
            description   one sentence on what the check does
            needs_target  True for email and sms (an address or number to send to)

    run_check(name: str, *, to: str | None = None) -> dict
        Never raises. Returns:
            name     the check's name
            status   "pass" | "fail" | "skipped"
            detail   one or two plain-English sentences
            data     dict of non-secret facts (mode, ids, timings...)
        An unknown name raises KeyError (the only exception allowed).
"""

from __future__ import annotations

CHECKS: list[dict] = [
    {"name": "email", "label": "Email (SMTP)", "description": "Sends one real email.", "needs_target": True},
    {"name": "sms", "label": "Texts (Twilio)", "description": "Sends one real text message.", "needs_target": True},
    {"name": "stripe", "label": "Payments (Stripe)", "description": "Checks the key, prices and webhook.", "needs_target": False},
    {"name": "s3", "label": "Uploads (S3)", "description": "Uploads, reads back and deletes a tiny file.", "needs_target": False},
]


def run_check(name: str, *, to: str | None = None) -> dict:
    if name not in {check["name"] for check in CHECKS}:
        raise KeyError(name)
    return {"name": name, "status": "skipped", "detail": "Not built yet.", "data": {}}
