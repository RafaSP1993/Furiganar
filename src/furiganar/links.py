"""Link addresses: only http, https and mailto, up to 2048 characters, with no spaces or control characters."""

import re
from urllib.parse import urlsplit

MAX_LINK_LENGTH = 2048
# The same rule as the editor's (esquema.ts): scheme, then something that is not a space or a control character.
VALID_LINK = re.compile(r"(?:https?://[^\s\x00-\x1f\x7f]+|mailto:[^\s\x00-\x1f\x7f]+)\Z", re.IGNORECASE)


def valid_link(address: str) -> bool:
    """Return whether ``address`` is a link the app writes and opens."""
    if len(address) > MAX_LINK_LENGTH or not VALID_LINK.match(address):
        return False
    try:
        parts = urlsplit(address)
    except ValueError:
        return False
    return parts.scheme.lower() == "mailto" or bool(parts.hostname)


def complete_link(text: str) -> str:
    """Return the address as typed, with "https://" or "mailto:" added when it has no scheme (example.com)."""
    text = text.strip()
    if not text or re.match(r"[a-z][a-z0-9+.-]*:", text, re.IGNORECASE):
        return text
    if "@" in text and "/" not in text:
        return "mailto:" + text
    return "https://" + text
