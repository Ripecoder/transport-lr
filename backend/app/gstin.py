"""GSTIN normalisation and validation.

A GSTIN is 15 characters: 2-digit state code, 10-character PAN
(5 letters, 4 digits, 1 letter), a 1-character entity code, the letter Z and a
1-character checksum.
"""

import re
from typing import Optional

GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

GSTIN_ERROR = "Invalid GSTIN: expected 15 characters in the standard GSTIN format (e.g. 27ABCDE1234F1Z5)"


def normalize_gstin(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    if not isinstance(value, str):
        return value
    cleaned = value.strip().upper()
    return cleaned or None


def validate_gstin(value: Optional[str]) -> Optional[str]:
    """Return the normalised GSTIN or raise ValueError for an invalid value."""
    normalized = normalize_gstin(value)
    if normalized is None:
        return None
    if not GSTIN_PATTERN.match(normalized):
        raise ValueError(GSTIN_ERROR)
    return normalized
