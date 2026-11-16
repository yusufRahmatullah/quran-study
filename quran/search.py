import re
from dataclasses import dataclass
from typing import Literal

from .ar_norm import ar_match_spans, has_arabic

SearchField = Literal['all', 'ar', 'my', 'en', 'wbw', 'id', 'wbw_id']

_TOKEN_RE = re.compile(r"[\w']+", re.UNICODE)


@dataclass(frozen=True)
class FindMatch:
    surah: int
    ayah: int
    field: str
    snippet: str


def _tokens(text: str) -> list[str]:
    return _TOKEN_RE.findall(text)


def _ayah_match(
    query: str,
    text: str,
    *,
    exact: bool,
    case_insensitive: bool,
    word_tokens: bool = False,
) -> bool:
    if not text:
        return False
    if not exact:
        if case_insensitive:
            return query.casefold() in text.casefold()
        return query in text

    cmp_q = query.casefold() if case_insensitive else query
    tokens = _tokens(text) if word_tokens else text.split()
    for token in tokens:
        cmp_t = token.casefold() if case_insensitive else token
        if cmp_t == cmp_q:
            return True
    return False


def _word_match(query: str, text: str, *, exact: bool) -> bool:
    if not text:
        return False
    if exact:
        return query.casefold() == text.casefold()
    return query.casefold() in text.casefold()


def _snippet(text: str, max_len: int = 140) -> str:
    text = text.replace('\n', ' ').strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1] + '…'


def search(
    store,
    query: str,
    *,
    field: SearchField = 'all',
    exact: bool = False,
) -> list[FindMatch]:
    query = query.strip()
    if not query:
        return []

    seen: set[tuple[int, int]] = set()
    results: list[FindMatch] = []

    def add(surah: int, ayah: int, match_field: str, snippet: str) -> None:
        key = (surah, ayah)
        if key in seen:
            return
        seen.add(key)
        results.append(FindMatch(surah, ayah, match_field, snippet))

    # In 'all' mode only try Arabic text when the query has Arabic letters.
    if field == 'ar' or (field == 'all' and has_arabic(query)):
        for (surah, ayah), text in store.iter_arabic():
            if ar_match_spans(text, query, exact=exact):
                add(surah, ayah, 'ar', text)

    if field in ('all', 'my'):
        for (surah, ayah), text in store.iter_my_translit():
            if _ayah_match(query, text, exact=exact, case_insensitive=False):
                add(surah, ayah, 'my', text)

    if field in ('all', 'en'):
        for (surah, ayah), text in store.iter_en_translit():
            if _ayah_match(query, text, exact=exact, case_insensitive=True):
                add(surah, ayah, 'en', text)

    if field in ('all', 'id'):
        for (surah, ayah), text in store.iter_id_translation():
            if _ayah_match(
                query, text, exact=exact, case_insensitive=True, word_tokens=True
            ):
                add(surah, ayah, 'id', _snippet(text))

    if field in ('all', 'wbw'):
        for surah, ayah, translit in store.iter_wbw_translit():
            if _word_match(query, translit, exact=exact):
                add(surah, ayah, 'wbw', translit)

    if field in ('all', 'wbw_id'):
        for surah, ayah, gloss in store.iter_wbw_id():
            if _word_match(query, gloss, exact=exact):
                add(surah, ayah, 'wbw_id', gloss)

    results.sort(key=lambda m: (m.surah, m.ayah))
    return results
