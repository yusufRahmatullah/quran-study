from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_HADITH_DIR = Path(__file__).resolve().parents[1] / 'processed' / 'hadith'
_META_PATH = _HADITH_DIR / 'meta.json'
_BOOKS_DIR = _HADITH_DIR / 'books'
_TOKEN_RE = re.compile(r"[\w']+", re.UNICODE)
_REF_RE = re.compile(r'^\s*([a-z][a-z0-9-]*)\s*:\s*(\d+)\s*$', re.IGNORECASE)


def _snippet(text: str, max_len: int = 160) -> str:
    text = text.replace('\n', ' ').strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1] + '…'


def _match_text(query: str, text: str, *, exact: bool) -> bool:
    if not text:
        return False
    if not exact:
        return query.casefold() in text.casefold()

    cmp_q = query.casefold()
    for token in _TOKEN_RE.findall(text):
        if token.casefold() == cmp_q:
            return True
    for token in text.split():
        if token.casefold() == cmp_q:
            return True
    return False


class HadithStore:
    def __init__(self) -> None:
        self._meta: dict[str, Any] | None = None
        self._books: dict[str, list[dict[str, Any]]] = {}
        self._by_number: dict[str, dict[int, dict[str, Any]]] = {}
        self._slug_set: set[str] = set()

    def available(self) -> bool:
        return _META_PATH.is_file()

    def _ensure_meta(self) -> None:
        if self._meta is not None:
            return
        if not self.available():
            self._meta = {'books': [], 'total': 0}
            return
        self._meta = json.loads(_META_PATH.read_text(encoding='utf-8'))
        self._slug_set = {book['slug'] for book in self._meta.get('books', [])}

    def books(self) -> list[dict[str, Any]]:
        self._ensure_meta()
        assert self._meta is not None
        return list(self._meta.get('books', []))

    def meta(self) -> dict[str, Any]:
        self._ensure_meta()
        assert self._meta is not None
        return dict(self._meta)

    def book_meta(self, slug: str) -> dict[str, Any] | None:
        slug = slug.lower()
        for book in self.books():
            if book['slug'] == slug:
                return book
        return None

    def _load_book(self, slug: str) -> None:
        slug = slug.lower()
        if slug in self._books:
            return
        path = _BOOKS_DIR / f'{slug}.json'
        if not path.is_file():
            raise KeyError(f'unknown book: {slug}')
        rows = json.loads(path.read_text(encoding='utf-8'))
        self._books[slug] = rows
        self._by_number[slug] = {int(row['number']): row for row in rows}

    def get(self, slug: str, number: int) -> dict[str, Any] | None:
        self._ensure_meta()
        slug = slug.lower()
        if slug not in self._slug_set:
            return None
        self._load_book(slug)
        row = self._by_number[slug].get(number)
        if not row:
            return None
        meta = self.book_meta(slug) or {}
        count = int(meta.get('count', len(self._books[slug])))
        prev_ref = None
        next_ref = None
        if number > 1:
            prev_ref = {'book': slug, 'number': number - 1}
        if number < count:
            next_ref = {'book': slug, 'number': number + 1}
        return {
            'book': slug,
            'book_name': meta.get('name', slug),
            'book_name_short': meta.get('name_short', slug),
            'number': number,
            'ref': f'{slug}:{number}',
            'arab': row.get('arab', ''),
            'id': row.get('id', ''),
            'book_count': count,
            'prev': prev_ref,
            'next': next_ref,
        }

    def parse_ref(self, text: str) -> tuple[str, int] | None:
        self._ensure_meta()
        m = _REF_RE.match(text.strip())
        if not m:
            return None
        slug = m.group(1).lower()
        number = int(m.group(2))
        if slug not in self._slug_set:
            return None
        return slug, number

    def search(
        self,
        query: str,
        *,
        book: str = '',
        exact: bool = False,
        limit: int = 30,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        self._ensure_meta()
        q = query.strip()
        if not q:
            return [], 0

        book_filter = book.strip().lower()
        matches: list[dict[str, Any]] = []
        for meta in self.books():
            slug = meta['slug']
            if book_filter and slug != book_filter:
                continue
            self._load_book(slug)
            for row in self._books[slug]:
                text = row.get('id', '')
                if not _match_text(q, text, exact=exact):
                    continue
                number = int(row['number'])
                matches.append({
                    'book': slug,
                    'book_name': meta.get('name', slug),
                    'number': number,
                    'ref': f'{slug}:{number}',
                    'snippet': _snippet(text),
                    'id': text,
                })

        total = len(matches)
        return matches[offset:offset + limit], total

    def random_ref(self) -> dict[str, Any] | None:
        import random

        catalog = self.books()
        if not catalog:
            return None
        weights = [int(book['count']) for book in catalog]
        total = sum(weights)
        if not total:
            return None
        pick = random.randrange(total)
        chosen = catalog[-1]
        for book, weight in zip(catalog, weights):
            if pick < weight:
                chosen = book
                break
            pick -= weight
        slug = chosen['slug']
        self._load_book(slug)
        number = random.randint(1, int(chosen['count']))
        return self.get(slug, number)
