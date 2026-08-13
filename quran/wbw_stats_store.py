import json
import os
import sys
from typing import Any
from urllib.parse import unquote

_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))

_FIELDS = frozenset({'ar', 'ar_norm', 'id', 'en'})

_ID_STOP = frozenset({
    'dari', 'dan', 'di', 'dalam', 'tidak', 'atau', 'pada', 'ke', 'yang',
    'untuk', 'dengan', 'adalah', 'akan', 'ini', 'itu', 'oleh', 'juga',
    'bahwa', 'jika', 'kamu', 'kalian', 'mereka', 'dia', 'nya', 'telah',
    'orang-orang yang', 'dan tidak', 'bagi', 'atas', 'apa', 'kecuali',
    'sesungguhnya', 'kemudian', 'bagi kalian', 'orang yang', 'di antara',
    'adapun', 'maka', 'lagi', 'serta', 'hanya', 'antara', 'setiap',
    'semua', 'satu', 'dua', 'tiga', 'empat', 'lima', 'enam', 'tujuh',
    'delapan', 'sembilan', 'sepuluh', 'seratus', 'seribu', 'seperti',
    'juga tidak', 'bukan', 'ialah', 'sungguh', 'benar', 'katakanlah',
})

_EN_STOP = frozenset({
    'the', 'and', 'of', 'in', 'to', 'not', 'that', 'from', 'for', 'with',
    'on', 'or', 'what', 'when', 'indeed', 'those', 'who', 'except',
    'are', 'was', 'were', 'be', 'by', 'an', 'a', 'at', 'as', 'their', 'they',
    'them', 'you', 'your', 'he', 'she', 'it', 'his', 'her', 'its', 'our',
    'we', 'us', 'but', 'if', 'then', 'so', 'no', 'all', 'any', 'can', 'will',
    'would', 'which', 'this', 'these', 'there', 'into', 'than', 'also',
    'and not', '(of)', '(the)', '(in)', '(to)', '(is)', '(are)', '(be)',
})


def _wbw_path(name: str) -> str:
    return os.path.join(_ROOT, 'processed', 'wbw', name)


def _load_json(path: str) -> Any:
    if not os.path.isfile(path):
        print(f'missing wbw stats file: {path}', file=sys.stderr)
        print('run scripts/build_wbw_stats.py', file=sys.stderr)
        sys.exit(1)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


class WbwStatsStore:
    def __init__(self) -> None:
        self._stats: dict | None = None
        self._catalog: dict | None = None
        self._indexes: dict[str, dict] = {}

    def available(self) -> bool:
        return os.path.isfile(_wbw_path('stats.json')) and os.path.isfile(_wbw_path('catalog.json'))

    def _ensure_meta(self) -> None:
        if self._stats is not None:
            return
        self._stats = _load_json(_wbw_path('stats.json'))
        self._catalog = _load_json(_wbw_path('catalog.json'))

    def _ensure_index(self, field: str) -> dict:
        if field not in _FIELDS:
            raise KeyError(f'unknown field: {field}')
        if field not in self._indexes:
            self._indexes[field] = _load_json(_wbw_path(f'index_{field}.json'))
        return self._indexes[field]

    def stats(self) -> dict:
        self._ensure_meta()
        assert self._stats is not None
        return self._stats

    def surah_stats(self, surah: int) -> dict | None:
        self._ensure_meta()
        assert self._stats is not None
        for row in self._stats['surahs']:
            if row['surah'] == surah:
                return row
        return None

    def list_words(
        self,
        field: str,
        *,
        q: str = '',
        limit: int = 50,
        offset: int = 0,
        content_only: bool = False,
    ) -> dict:
        self._ensure_meta()
        assert self._catalog is not None
        if field not in _FIELDS:
            raise KeyError(f'unknown field: {field}')

        items = self._catalog[field]
        if content_only:
            stop = _ID_STOP if field == 'id' else _EN_STOP if field == 'en' else frozenset()
            items = [i for i in items if i['key'] not in stop and len(i['key']) > 1]

        query = q.strip().lower()
        if query:
            items = [
                i for i in items
                if query in i['key'] or query in i['label'].lower()
            ]

        page = items[offset:offset + limit]
        return {
            'field': field,
            'query': q,
            'content_only': content_only,
            'total': len(items),
            'offset': offset,
            'limit': limit,
            'words': page,
        }

    def top_words(self, field: str, *, limit: int = 30, content_only: bool = False) -> list[dict]:
        self._ensure_meta()
        assert self._stats is not None
        key = f'{field}_content' if content_only and field in ('id', 'en') else field
        words = self._stats['top_words'].get(key, self._stats['top_words'].get(field, []))
        return words[:limit]

    def word_detail(self, field: str, key: str, *, limit: int = 100, offset: int = 0) -> dict:
        key = unquote(key)
        index = self._ensure_index(field)
        occurrences = index.get(key, [])
        if not occurrences:
            raise KeyError(key)

        page = occurrences[offset:offset + limit]
        label = key
        self._ensure_meta()
        assert self._catalog is not None
        for item in self._catalog[field]:
            if item['key'] == key:
                label = item['label']
                break

        ayah_keys = {(o['surah'], o['ayah']) for o in occurrences}
        return {
            'field': field,
            'key': key,
            'label': label,
            'token_count': len(occurrences),
            'ayah_count': len(ayah_keys),
            'total_occurrences': len(occurrences),
            'offset': offset,
            'limit': limit,
            'occurrences': page,
        }
