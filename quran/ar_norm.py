"""Shared Arabic surface-form normalization for word lookup."""

from __future__ import annotations

import re

_DIACRITICS_RE = re.compile(r'[\u064B-\u065F\u0670\u06D6-\u06ED\u0640]')
_TATWEEL_RE = re.compile(r'\u0640+')

_CHAR_MAP = (
    ('ٱ', 'ا'), ('أ', 'ا'), ('إ', 'ا'), ('آ', 'ا'), ('ٲ', 'ا'), ('ٳ', 'ا'),
    ('ى', 'ي'), ('ئ', 'ي'), ('ؤ', 'و'), ('ة', 'ه'),
    ('ﻻ', 'لا'), ('لآ', 'لا'), ('لأ', 'لا'), ('لإ', 'لا'),
)


def normalize_ar(text: str, *, strip_article: bool = False) -> str:
    """Normalize Arabic for grouping/search (diacritics, alef, hamza carriers)."""
    text = _DIACRITICS_RE.sub('', text)
    text = _TATWEEL_RE.sub('', text)
    for src, dst in _CHAR_MAP:
        text = text.replace(src, dst)
    text = re.sub(r'\s+', '', text).strip()
    if strip_article and text.startswith('ال') and len(text) > 2:
        text = text[2:]
    return text
