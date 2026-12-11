"""Small text helpers."""

import os
import re


def collapse_spaces(text: str) -> str:
    """Replace runs of whitespace with one space."""
    return " ".join(text.split())
