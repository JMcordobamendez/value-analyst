"""How a ticker is compared: the one rule the SEC adapter and the store share."""

from __future__ import annotations

import re


def ticker_key(text: str) -> str:
    """The SEC writes share classes with a dash (BRK-B); people write BRK.B, BRK B or BRK/B."""
    return re.sub(r"[.\s/_-]+", "-", text.strip().upper())
