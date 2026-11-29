"""Decode MIME parameters that use RFC 2231 continuations and encoding.

RFC 2231 extends MIME parameter values with two features:

* Continuation segments: a parameter may be split across several
  ``name*0``, ``name*1`` ... parts.
* Character set and language tagging: ``name*=charset'lang'value`` or
  ``name*0*=charset'lang'value``.

The decoder here takes a mapping of parameter names to their raw
string values (as a header parser would produce) and returns a new
mapping where all continuations have been joined and percent-encoded
bytes have been decoded using the declared character set.
"""

from __future__ import annotations

import re
from typing import Dict, Iterable, List, Mapping, Optional, Tuple

__all__ = ["decode_parameter"]

# Matches a parameter name with an optional continuation index and an
# optional trailing asterisk marking an extended (encoded) value.
# Examples: "filename", "filename*", "filename*0", "filename*0*"
_PARAM_RE = re.compile(
    r"^(?P<base>[^*]+)"
    r"(?:\*(?P<index>\d+))?"
    r"(?P<encoded>\*)?$"
)

# Matches the optional charset'language' prefix of an extended value.
# The charset is required when the prefix is present; the language may
# be empty.
_EXTENDED_RE = re.compile(
    r"^(?P<charset>[^']+)'(?P<language>[^']*)'(?P<value>.*)$",
    re.DOTALL,
)


def _percent_decode(text: str) -> bytes:
    """Decode percent-escapes into bytes.

    RFC 2231 uses percent-encoding over the raw octets of the value.
    ``urllib.parse.unquote_to_bytes`` would be the obvious choice, but
    it is lenient about invalid escapes; we want a strict decoder that
    raises ``ValueError`` on malformed input so the caller can detect
    corruption instead of silently producing the wrong bytes.
    """
    out = bytearray()
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "%":
            if i + 2 >= n:
                raise ValueError("truncated percent escape")
            hex_digits = text[i + 1 : i + 3]
            try:
                out.append(int(hex_digits, 16))
            except ValueError as exc:
                raise ValueError(
                    "invalid percent escape: %r" % ("%" + hex_digits,)
                ) from exc
            i += 3
        else:
            # Non-ASCII characters in the raw header are unusual but
            # allowed by some producers; encode them as UTF-8 so the
            # byte-level decoding below has a consistent input.
            out.extend(ch.encode("utf-8"))
            i += 1
    return bytes(out)


def _decode_segment(segment: str, encoded: bool) -> bytes:
    """Return the bytes represented by one segment of a parameter."""
    if encoded:
        return _percent_decode(segment)
    return segment.encode("utf-8")


def _split_extended(value: str) -> Tuple[Optional[str], str]:
    """Split an extended value into (charset, rest).

    The charset/language prefix is only recognised on the *first*
    segment of an extended parameter. Subsequent segments are pure
    percent-encoded data with no prefix, so we return ``None`` for the
    charset when the prefix is absent.
    """
    match = _EXTENDED_RE.match(value)
    if match is None:
        return None, value
    return match.group("charset"), match.group("value")


def _decode_bytes(data: bytes, charset: Optional[str]) -> str:
    """Decode bytes using the declared charset.

    If no charset was declared we assume UTF-8, which is the de facto
    default for modern mail. Unknown charsets fall back to UTF-8 with
    ``surrogateescape`` so that a single bad parameter does not make
    the whole header undecodable.
    """
    if charset is None:
        return data.decode("utf-8", errors="surrogateescape")
    try:
        return data.decode(charset, errors="strict")
    except (LookupError, UnicodeDecodeError):
        return data.decode("utf-8", errors="surrogateescape")


def _collect(
    raw: Mapping[str, str],
) -> Dict[str, List[Tuple[int, bool, str]]]:
    """Group raw parameter entries by their base name.

    Returns a mapping from base name to a list of
    ``(index, encoded, value)`` tuples. Plain parameters (no asterisk)
    are stored with index ``-1`` so they sort before continuations.
    """
    groups: Dict[str, List[Tuple[int, bool, str]]] = {}
    for name, value in raw.items():
        match = _PARAM_RE.match(name)
        if match is None:
            # Not a shape we understand; pass it through unchanged by
            # treating it as a plain parameter.
            groups.setdefault(name, []).append((-1, False, value))
            continue
        base = match.group("base")
        index_str = match.group("index")
        encoded = match.group("encoded") is not None
        if index_str is None:
            index = -1
        else:
            index = int(index_str)
        groups.setdefault(base, []).append((index, encoded, value))
    return groups


def _join_segments(
    segments: Iterable[Tuple[int, bool, str]],
) -> Tuple[bytes, Optional[str]]:
    """Join segments and return (bytes, charset).

    Segments are sorted by their numeric index. The first segment may
    carry a charset/language prefix; that charset applies to the whole
    parameter.
    """
    ordered = sorted(segments, key=lambda item: item[0])
    charset: Optional[str] = None
    parts: List[bytes] = []
    for position, (_, encoded, value) in enumerate(ordered):
        if encoded and position == 0:
            charset, value = _split_extended(value)
        parts.append(_decode_segment(value, encoded))
    return b"".join(parts), charset


def decode_parameter(raw: Mapping[str, str]) -> Dict[str, str]:
    """Decode a mapping of raw MIME parameters.

    ``raw`` maps parameter names exactly as they appear in the header
    (for example ``"filename*0*"``) to their raw string values. The
    return value maps base parameter names (``"filename"``) to their
    decoded values.

    Continuation segments are joined in numeric order. If a parameter
    has both a plain form and an extended form, the extended form wins,
    matching the behaviour of common mail clients.

    Malformed percent escapes raise :class:`ValueError`; unknown
    character sets and undecodable bytes fall back to UTF-8 with
    ``surrogateescape`` so the rest of the header remains usable.
    """
    groups = _collect(raw)
    result: Dict[str, str] = {}
    for base, segments in groups.items():
        # Prefer an extended segment over a plain one when both exist.
        extended = [seg for seg in segments if seg[1]]
        chosen = extended if extended else segments
        data, charset = _join_segments(chosen)
        result[base] = _decode_bytes(data, charset)
    return result
