from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .data import parse_ref
from .surahs import name as surah_name

_PAGES_PATH = Path(__file__).resolve().parents[1] / 'processed' / 'pages.json'
_LINES_PATH = Path(__file__).resolve().parents[1] / 'processed' / 'page_lines.json'
_REF_RE = re.compile(r'^\s*(\d{1,3})\s*:\s*(\d{1,3})\s*$')


class PageStore:
    def __init__(self) -> None:
        self._pages: dict[str, dict[str, Any]] = {}
        self._ref_to_page: dict[tuple[int, int], int] = {}
        self._surah_to_pages: dict[int, set[int]] = {}
        self._lines: dict[str, list[dict[str, Any]]] | None = None
        self._loaded = False

    def available(self) -> bool:
        return _PAGES_PATH.is_file()

    def _ensure(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        if not self.available():
            return
        raw = json.loads(_PAGES_PATH.read_text())
        for key, row in raw.items():
            page = int(row['page'])
            ayahs = []
            for a in row.get('ayah') or []:
                surah = int(a['surah'])
                ayah = int(a['number_in_surah'])
                ayahs.append({
                    'global_number': int(a['number']),
                    'surah': surah,
                    'ayah': ayah,
                    'ref': f'{surah}:{ayah}',
                    'surah_name': surah_name(surah),
                    'juz': a.get('juz'),
                    'hizb_quarter': a.get('hizb_quarter'),
                })
                self._ref_to_page[(surah, ayah)] = page
                self._surah_to_pages.setdefault(surah, set()).add(page)
            self._pages[str(page)] = {
                'page': page,
                'juz': row.get('juz') or [],
                'ayahs': ayahs,
            }

    def page_count(self) -> int:
        self._ensure()
        return 604 if self._pages else 0

    def get_page(self, page: int) -> dict | None:
        self._ensure()
        return self._pages.get(str(page))

    def lines(self, page: int) -> list[dict[str, Any]]:
        """The page's 15-line layout from page_lines.json (scripts/fetch_page_lines.py)."""
        if self._lines is None:
            self._lines = json.loads(_LINES_PATH.read_text()) if _LINES_PATH.is_file() else {}
        return self._lines.get(str(page), [])

    def page_for_ref(self, surah: int, ayah: int) -> int | None:
        self._ensure()
        return self._ref_to_page.get((surah, ayah))

    def search(self, query: str, *, limit: int = 40) -> list[dict]:
        self._ensure()
        q = query.strip()
        if not q:
            return []

        results: list[dict] = []
        seen_pages: set[int] = set()

        def page_range(page: int) -> tuple[str, str]:
            data = self.get_page(page)
            if not data or not data['ayahs']:
                return '', ''
            ayahs = data['ayahs']
            return ayahs[0]['ref'], ayahs[-1]['ref']

        def add_page(page: int, reason: str, ref: str = '') -> None:
            if page in seen_pages:
                return
            seen_pages.add(page)
            first_ref, last_ref = page_range(page)
            results.append({
                'page': page,
                'reason': reason,
                'ref': ref,
                'first_ref': first_ref,
                'last_ref': last_ref,
            })

        m = _REF_RE.match(q)
        if m:
            surah, ayah = int(m.group(1)), int(m.group(2))
            page = self.page_for_ref(surah, ayah)
            if page:
                add_page(page, f'Ayah {surah}:{ayah}', f'{surah}:{ayah}')
            return results[:limit]

        if q.isdigit():
            n = int(q)
            if 1 <= n <= 114:
                for page in sorted(self._surah_to_pages.get(n, set())):
                    add_page(page, f'Surah {n} — {surah_name(n)}')
                return results[:limit]
            if 1 <= n <= self.page_count():
                add_page(n, f'Mushaf page {n}')
                return results[:limit]

        try:
            surah, ayah = parse_ref(q.replace(':', ' '))
            page = self.page_for_ref(surah, ayah)
            if page:
                add_page(page, f'Ayah {surah}:{ayah}', f'{surah}:{ayah}')
                return results[:limit]
        except ValueError:
            pass

        q_lower = q.casefold()
        q_norm = re.sub(r'[\s\-]+', '', q_lower)
        for surah in range(1, 115):
            label = surah_name(surah).casefold()
            label_norm = re.sub(r'[\s\-]+', '', label)
            if (
                q_lower not in label
                and q_norm not in label_norm
                and q_lower not in str(surah)
            ):
                continue
            for page in sorted(self._surah_to_pages.get(surah, set())):
                add_page(page, f'Surah {surah} — {surah_name(surah)}')

        return results[:limit]
