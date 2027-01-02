"""A WebSocket dial that cannot be redirected to an address nobody approved.

The live clients send a key, speech and sometimes pictures in their connection headers and first messages.
websockets follows redirects from version 14 on; an approved address (a gateway, a relay on this computer or
a provider's own) is the only destination those may reach, so both of its redirect hooks end the dial instead.
"""

from __future__ import annotations


def _stay(redirected: object) -> Exception:
    if isinstance(redirected, Exception):
        return redirected
    raise ConnectionError("redirected")


def without_redirects(dialing):
    """`websockets.connect(...)` with its redirect hooks replaced, for the caller to await."""
    for follows in ("process_redirect", "handle_redirect"):
        if hasattr(dialing, follows):
            setattr(dialing, follows, _stay)
    return dialing
