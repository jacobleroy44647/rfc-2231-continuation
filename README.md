# rfc-2231-continuation

Decode MIME parameter values that use RFC 2231 continuation segments and character set encoding.

## Usage

```python
from rfc_2231_continuation import decode_parameter

raw = {
    "filename*0*": "utf-8''long%20",
    "filename*1*": "file%20",
    "filename*2*": "name.txt",
}
print(decode_parameter(raw))
# {'filename': 'long file name.txt'}
```

The function takes a mapping of raw parameter names to their raw string values and returns a new mapping keyed by the base parameter name. Continuation segments (`name*0`, `name*1`, ...) are joined in numeric order, and percent-encoded bytes are decoded using the declared character set.

## Why this exists

Header parsers typically hand back a flat dictionary of parameter names and values. RFC 2231 spreads a single logical value across multiple keys and wraps it in a `charset'language'` prefix. Reassembling that by hand is fiddly: the segment order is numeric, not lexicographic, and the prefix only appears on the first segment. This library does that reassembly in one step.

The trade-off is strictness. Malformed percent escapes raise `ValueError` so corruption is visible, but unknown character sets and undecodable bytes fall back to UTF-8 with `surrogateescape` so one bad parameter does not make the whole header undecodable. If a parameter has both a plain form and an extended form, the extended form wins.

## Edge cases

Continuation indices are sorted numerically, so `name*10` comes after `name*2`. If you rely on the raw insertion order of a plain `dict`, do not: the library sorts by index. A parameter with a missing `name*0` segment is still joined from whatever segments are present, in order.

## Design notes

The window stores values eagerly rather than keeping running aggregates. Running
sums drift with floating point over long streams, and recomputing from a small
buffer is cheap enough that the drift is not worth the speed.

