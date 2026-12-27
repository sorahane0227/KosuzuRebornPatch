#!/usr/bin/env python3
"""Extra preservation rules shared by translation tools.

KZTP's core validator enforces TMP tags, composite placeholders and printf
placeholders.  Some game strings also carry literal substitution tokens that
the runtime replaces or parses itself: ``@N``, ``?N``, ``$directive`` lines and
URLs.  Those must survive translation untouched even though the core format
does not need to understand them.
"""
from __future__ import annotations

import re

AT_RE = re.compile(r"@\d+")
QUESTION_RE = re.compile(r"\?\d+")
DOLLAR_RE = re.compile(r"(?m)^[ \t]*\$[^\n]+")
URL_RE = re.compile(r"https?://[^\s<>\"']+")


class ExtraTokenError(ValueError):
    pass


def _sequences(source: str, translation: str) -> list[tuple[str, list[str], list[str]]]:
    return [
        ("@N", AT_RE.findall(source), AT_RE.findall(translation)),
        ("?N", QUESTION_RE.findall(source), QUESTION_RE.findall(translation)),
        ("$directive", DOLLAR_RE.findall(source), DOLLAR_RE.findall(translation)),
        ("URL", URL_RE.findall(source), URL_RE.findall(translation)),
    ]


def validate_extra_tokens(source: str, translation: str, where: str = "item") -> None:
    for name, expected, actual in _sequences(source, translation):
        if expected != actual:
            raise ExtraTokenError(
                f"{where}: {name} tokens changed: expected {len(expected)}, got {len(actual)} "
                "or order/content differs"
            )


def extra_token_warnings(source: str, translation: str) -> list[str]:
    warns: list[str] = []
    for name, expected, actual in _sequences(source, translation):
        if expected != actual:
            warns.append(f"extra_token_changed:{name}")
    return warns
