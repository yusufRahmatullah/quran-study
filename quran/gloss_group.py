"""Group Indonesian WBW glosses by core meaning.

Heuristic normalizer: strips pronoun attachments, particles, and filler
phrases so variants like "sebelumnya", "sebelum mereka", and "seseorangpun"
collapse to a shared group key ("sebelum", "seorang").
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

_PARENS_RE = re.compile(r'\([^)]*\)')
_LEADING_CONJ = frozenset({'dan', 'atau', 'maka', 'lalu', 'serta'})
_PRONOUNS = frozenset({
    'aku', 'ku', 'mu', 'nya', 'kami', 'kita', 'kamu', 'kalian', 'mereka', 'kau', 'dia',
})
_FILLER_WORDS = frozenset({'salah', 'satu', 'antara', 'di', 'dari', 'ke', 'pada', 'yang'})
_PARTICLE_SUFFIXES = ('pun', 'lah', 'kah', 'tah')
_POSSESSIVE_SUFFIXES = ('ku', 'mu', 'nya', 'kami', 'kamu', 'kalian')
_PHRASE_REMOVALS = (
    'diantara mereka',
    'di antara mereka',
    'dari antara mereka',
    'salah seorang',
    'salah satu',
    'antara mereka',
)
_HEAD_ALIASES = {
    'seseorang': 'seorang',
    'seseorangpun': 'seorang',
}
_CANON_ALIASES = {
    'dahulu': 'sebelum',
    'sesudah': 'setelah',
    'kemudian': 'setelah',
    'kemudiannya': 'setelah',
}


def _strip_possessive_suffix(word: str) -> str:
    for suffix in _POSSESSIVE_SUFFIXES:
        if word.endswith(suffix) and len(word) > len(suffix) + 2:
            return word[: -len(suffix)]
    return word


def _strip_particle_suffix(word: str) -> str:
    for suffix in _PARTICLE_SUFFIXES:
        if word.endswith(suffix) and len(word) > len(suffix) + 2:
            return word[: -len(suffix)]
    return word


def _normalize_base(gloss: str) -> str:
    g = gloss.lower().strip()
    g = _PARENS_RE.sub('', g).strip()
    if '/' in g:
        g = g.split('/')[0].strip()
    for phrase in _PHRASE_REMOVALS:
        g = g.replace(phrase, ' ')
    g = re.sub(r'\s+', ' ', g).strip(' ,;.-')
    return g


def gloss_group_key(gloss: str) -> str:
    """Return a stable key for grouping gloss variants with the same core sense."""
    if not gloss or not gloss.strip():
        return ''

    g = _normalize_base(gloss)
    if not g:
        return ''

    if g in _HEAD_ALIASES:
        return _HEAD_ALIASES[g]

    words = g.split()
    while words and words[0] in _LEADING_CONJ:
        words.pop(0)
    if not words:
        return ''

    head = _HEAD_ALIASES.get(words[0], words[0])
    head = _strip_particle_suffix(head)
    head = _strip_possessive_suffix(head)
    head = _HEAD_ALIASES.get(head, head)

    if len(words) == 1:
        return _CANON_ALIASES.get(head, head)

    rest = words[1:]
    if all(w in _PRONOUNS or w in _FILLER_WORDS for w in rest):
        return _CANON_ALIASES.get(head, head)

    words[0] = head
    phrase = ' '.join(words)
    return _CANON_ALIASES.get(phrase, phrase)


def gloss_groups_for_occurrences(occurrences: list[dict]) -> list[dict]:
    """Build sorted group summaries from occurrence rows (uses ``id`` gloss)."""
    buckets: dict[str, list[dict]] = defaultdict(list)
    labels: dict[str, Counter[str]] = defaultdict(Counter)

    for occ in occurrences:
        gloss = occ.get('id') or ''
        key = gloss_group_key(gloss)
        if not key:
            key = gloss.strip().lower() or '(empty)'
        buckets[key].append(occ)
        if gloss:
            labels[key][gloss] += 1

    groups: list[dict] = []
    for key, items in buckets.items():
        ayah_keys = {(o['surah'], o['ayah']) for o in items}
        label = labels[key].most_common(1)[0][0] if labels[key] else key
        variants = [g for g, _ in labels[key].most_common(6)]
        groups.append({
            'key': key,
            'label': label,
            'token_count': len(items),
            'ayah_count': len(ayah_keys),
            'variants': variants,
        })

    groups.sort(key=lambda x: (-x['token_count'], x['key']))
    return groups
