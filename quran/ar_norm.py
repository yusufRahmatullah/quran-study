"""Shared Arabic surface-form normalization for word lookup."""

from __future__ import annotations

import re
from functools import lru_cache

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


_ARABIC_LETTER_RE = re.compile(r'[\u0621-\u064A\u0671-\u06D3]')
_NON_SPACE_RE = re.compile(r'\S+')


def has_arabic(text: str) -> bool:
    return bool(_ARABIC_LETTER_RE.search(text))


@lru_cache(maxsize=None)
def _norm_token(token: str) -> str:
    return normalize_ar(token)


def ar_match_spans(text: str, query: str, *, exact: bool = False) -> list[tuple[int, int]]:
    """Character spans in `text` (original, diacritized) that match `query`.

    Both sides are normalized word by word (diacritics, alef/hamza variants), so a
    bare query like ``الرحمن`` matches ``الرَّحْمٰنِ``. A query of several words must
    match consecutive words. Exact: whole words. Otherwise: the first query word may
    be the end of a word, the last the start of a word, and any in between whole
    words, which is the same as a substring match on the space-joined text.
    A word-level span is returned even when only part of the word matched.
    """
    q = [t for t in (_norm_token(w) for w in query.split()) if t]
    if not q:
        return []
    toks = [(m.start(), m.end(), _norm_token(m.group())) for m in _NON_SPACE_RE.finditer(text)]
    toks = [t for t in toks if t[2]]  # drop pause/stop marks that normalize to nothing
    n = len(q)
    spans: list[tuple[int, int]] = []
    for i in range(len(toks) - n + 1):
        window = [t[2] for t in toks[i:i + n]]
        if exact:
            ok = window == q
        elif n == 1:
            ok = q[0] in window[0]
        else:
            ok = (
                window[0].endswith(q[0])
                and window[1:-1] == q[1:-1]
                and window[-1].startswith(q[-1])
            )
        if ok:
            spans.append((toks[i][0], toks[i + n - 1][1]))
    return spans
