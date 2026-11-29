"""RFC 2231 continuation decoder.

This package exposes :func:`decode_parameter`, which turns a mapping of
MIME parameter names to raw values into a decoded mapping.
"""

from .core import decode_parameter

__all__ = ["decode_parameter"]
