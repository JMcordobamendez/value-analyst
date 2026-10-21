"""Byte-order marks: shared by the document reader and the inline XBRL reader."""

from __future__ import annotations

_BOMS = ((b"\xff\xfe\x00\x00", "utf-32"), (b"\x00\x00\xfe\xff", "utf-32"),
         (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16"))


def bom_codec(raw: bytes) -> str | None:
    """The codec of a UTF-16/32 byte-order mark, if the document starts with one."""
    return next((codec for bom, codec in _BOMS if raw.startswith(bom)), None)
