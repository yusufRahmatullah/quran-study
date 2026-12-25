import json
import os
import sys
from typing import Any
from urllib.parse import unquote

from quran.ar_norm import normalize_ar
from quran.gloss_group import gloss_group_key, gloss_groups_for_occurrences

_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def _corpus_path(name: str) -> str:
    return os.path.join(_ROOT, 'processed', 'corpus', name)


def _load_json(path: str) -> Any:
    if not os.path.isfile(path):
        print(f'missing corpus file: {path}', file=sys.stderr)
        print('run scripts/fetch_corpus.py && scripts/build_corpus.py', file=sys.stderr)
        sys.exit(1)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def root_label(root: str) -> str:
    return '-'.join(root) if root else root


class CorpusStore:
    def __init__(self) -> None:
        self._stats: dict | None = None
        self._catalog_roots: list[dict] | None = None
        self._catalog_lemmas: list[dict] | None = None
        self._index_root: dict | None = None
        self._index_lemma: dict | None = None
        self._tokens: dict | None = None
        self._roots_by_letter: dict | None = None
        self._search_forms: list[dict] | None = None
        self._pos_labels: dict | None = None
        self._catalog_meanings: list[dict] | None = None
        self._meanings_by_letter: dict | None = None
        self._index_meaning: dict | None = None

    def available(self) -> bool:
        return (
            os.path.isfile(_corpus_path('stats.json'))
            and os.path.isfile(_corpus_path('catalog_roots.json'))
            and os.path.isfile(_corpus_path('tokens.json'))
        )

    def _ensure_stats(self) -> None:
        if self._stats is not None:
            return
        self._stats = _load_json(_corpus_path('stats.json'))

    def _ensure_meta(self) -> None:
        self._ensure_stats()
        if self._catalog_roots is not None:
            return
        self._catalog_roots = _load_json(_corpus_path('catalog_roots.json'))
        self._catalog_lemmas = _load_json(_corpus_path('catalog_lemmas.json'))

    def _ensure_indexes(self) -> None:
        self._ensure_meta()
        if self._index_root is None:
            self._index_root = _load_json(_corpus_path('index_root.json'))
            self._index_lemma = _load_json(_corpus_path('index_lemma.json'))

    def _ensure_tokens(self) -> None:
        if self._tokens is None:
            self._tokens = _load_json(_corpus_path('tokens.json'))

    def _ensure_roots_by_letter(self) -> dict:
        if self._roots_by_letter is None:
            path = _corpus_path('roots_by_letter.json')
            if os.path.isfile(path):
                self._roots_by_letter = _load_json(path)
            else:
                self._ensure_meta()
                assert self._catalog_roots is not None
                grouped: dict[str, list[dict]] = {}
                for item in self._catalog_roots:
                    letter = item['key'][0] if item['key'] else ''
                    grouped.setdefault(letter, []).append(item)
                for letter in grouped:
                    grouped[letter].sort(key=lambda x: x['label'])
                self._roots_by_letter = grouped
        return self._roots_by_letter

    def _ensure_search_forms(self) -> list[dict]:
        if self._search_forms is not None:
            return self._search_forms
        self._ensure_indexes()
        assert self._index_root is not None
        forms: list[dict] = []
        seen: set[tuple[str, str, str]] = set()
        for root, occs in self._index_root.items():
            for occ in occs:
                ar = occ.get('ar') or ''
                lemma = occ.get('lemma') or ''
                if not ar:
                    continue
                key = (ar, root, lemma)
                if key in seen:
                    continue
                seen.add(key)
                forms.append({
                    'ar': ar,
                    'root': root,
                    'lemma': lemma,
                    'root_label': root_label(root),
                })
        self._search_forms = forms
        return self._search_forms

    def stats(self) -> dict:
        self._ensure_stats()
        assert self._stats is not None
        return self._stats

    def roots_for_ayah(self, surah: int, ayah: int) -> list[dict]:
        tokens = self.tokens_for_ayah(surah, ayah)
        seen: set[str] = set()
        roots: list[dict] = []
        for meta in tokens.values():
            root = meta.get('root')
            if not root or root in seen:
                continue
            seen.add(root)
            roots.append({'key': root, 'label': root_label(root)})
        roots.sort(key=lambda x: x['label'])
        return roots

    def shared_roots(
        self,
        surah_a: int,
        ayah_a: int,
        surah_b: int,
        ayah_b: int,
    ) -> list[dict]:
        a = {r['key'] for r in self.roots_for_ayah(surah_a, ayah_a)}
        b = {r['key'] for r in self.roots_for_ayah(surah_b, ayah_b)}
        return [{'key': r, 'label': root_label(r)} for r in sorted(a & b)]

    def ayahs_with(self, roots: list[str], lemmas: list[str]) -> list[tuple[int, int]]:
        """Ayahs that contain every given root and lemma. KeyError for an unknown one."""
        self._ensure_indexes()
        rows = [self._index_root[r] for r in roots] + [self._index_lemma[w] for w in lemmas]
        found = [{(o['surah'], o['ayah']) for o in row} for row in rows]
        return sorted(set.intersection(*found)) if found else []

    def enrich_occurrences(self, occurrences: list[dict]) -> list[dict]:
        self._ensure_tokens()
        assert self._tokens is not None
        enriched: list[dict] = []
        for occ in occurrences:
            row = dict(occ)
            key = f"{occ['surah']}|{occ['ayah']}"
            pos = str(occ.get('position', ''))
            meta = self._tokens.get(key, {}).get(pos, {})
            root = meta.get('root')
            row['root'] = root
            row['lemma'] = meta.get('lemma')
            row['pos'] = meta.get('pos')
            row['root_label'] = root_label(root) if root else ''
            if row.get('pos'):
                row['pos_label'] = self.pos_label(row['pos'])
            enriched.append(row)
        return enriched

    def pos_labels(self) -> dict:
        if self._pos_labels is not None:
            return self._pos_labels
        path = _corpus_path('pos_labels.json')
        if os.path.isfile(path):
            self._pos_labels = _load_json(path)
        else:
            self._pos_labels = {}
        return self._pos_labels

    def pos_label(self, tag: str) -> str:
        if not tag:
            return ''
        return self.pos_labels().get(tag, tag)

    def _enrich_occurrence_page(self, occurrences: list[dict]) -> list[dict]:
        page: list[dict] = []
        for occ in occurrences:
            row = dict(occ)
            if row.get('pos'):
                row['pos_label'] = self.pos_label(row['pos'])
            page.append(row)
        return page

    def letters(self) -> list[dict]:
        self._ensure_meta()
        assert self._stats is not None
        return self._stats.get('letters', [])

    def roots_for_letter(self, letter: str) -> list[dict]:
        letter = letter.strip()
        if not letter:
            return []
        grouped = self._ensure_roots_by_letter()
        return grouped.get(letter, [])

    def search(self, query: str, *, limit: int = 30) -> dict:
        query = query.strip()
        if not query:
            return {'query': query, 'total': 0, 'results': []}

        self._ensure_meta()
        assert self._catalog_roots is not None
        assert self._catalog_lemmas is not None
        qn = normalize_ar(query)
        results: list[dict] = []
        seen: set[tuple[str, str]] = set()

        def add(kind: str, root: str, lemma: str, label: str, extra: str = '') -> None:
            if not root:
                return
            dedupe = (kind, root if kind == 'root' else lemma)
            if dedupe in seen:
                return
            seen.add(dedupe)
            results.append({
                'kind': kind,
                'root': root,
                'root_label': root_label(root),
                'lemma': lemma,
                'label': label,
                'match': extra or label,
            })

        for item in self._catalog_roots:
            if query in item['key'] or query in item['label'] or qn in normalize_ar(item['key']):
                add('root', item['key'], '', item['label'])

        for item in self._catalog_lemmas:
            label = item['label']
            if query in label or qn in normalize_ar(label):
                add('lemma', item['root'], item['key'], label)

        for form in self._ensure_search_forms():
            ar = form['ar']
            if query in ar or qn in normalize_ar(ar):
                add('form', form['root'], form['lemma'], ar, ar)
            if len(results) >= limit * 3:
                break

        results.sort(key=lambda x: (0 if x['kind'] == 'form' else 1, x['label']))
        page = results[:limit]
        return {'query': query, 'total': len(results), 'results': page}

    def lemmas_for_letter(self, letter: str) -> list[dict]:
        letter = letter.strip()
        if not letter:
            return []
        self._ensure_meta()
        assert self._catalog_lemmas is not None
        items = [i for i in self._catalog_lemmas if i.get('key', '').startswith(letter)]
        items.sort(key=lambda x: (-x.get('token_count', 0), x.get('key', '')))
        return items

    def list_roots(
        self,
        *,
        q: str = '',
        limit: int = 50,
        offset: int = 0,
    ) -> dict:
        self._ensure_meta()
        assert self._catalog_roots is not None
        items = self._catalog_roots
        query = q.strip()
        if query:
            qn = query.replace('-', '').replace(' ', '')
            items = [
                i for i in items
                if query in i['label']
                or query in i['key']
                or qn in i['key']
            ]
        page = items[offset:offset + limit]
        return {
            'query': q,
            'total': len(items),
            'offset': offset,
            'limit': limit,
            'roots': page,
        }

    def root_detail(
        self,
        key: str,
        *,
        lemma: str = '',
        gloss_group: str = '',
        limit: int = 100,
        offset: int = 0,
    ) -> dict:
        key = unquote(key)
        self._ensure_indexes()
        assert self._index_root is not None
        assert self._catalog_roots is not None
        occurrences = list(self._index_root.get(key, []))
        if not occurrences:
            raise KeyError(key)

        lemma_filter = lemma.strip()
        if lemma_filter:
            occurrences = [o for o in occurrences if o.get('lemma') == lemma_filter]

        gloss_groups = gloss_groups_for_occurrences(occurrences)
        gloss_filter = gloss_group.strip()
        if gloss_filter:
            occurrences = [
                o for o in occurrences
                if gloss_group_key(o.get('id', '')) == gloss_filter
            ]

        label = root_label(key)
        lemma_count = 0
        for item in self._catalog_roots:
            if item['key'] == key:
                label = item['label']
                lemma_count = item['lemma_count']
                break

        lemmas: dict[str, dict] = {}
        for occ in self._index_root[key]:
            lem = occ.get('lemma') or ''
            if not lem:
                continue
            row = lemmas.setdefault(lem, {'lemma': lem, 'token_count': 0, 'ayah_count': 0, '_ayahs': set()})
            row['token_count'] += 1
            row['_ayahs'].add((occ['surah'], occ['ayah']))
        lemma_rows = []
        for lem, row in lemmas.items():
            lemma_rows.append({
                'lemma': lem,
                'token_count': row['token_count'],
                'ayah_count': len(row['_ayahs']),
            })
        lemma_rows.sort(key=lambda x: (-x['token_count'], x['lemma']))

        ayah_keys = {(o['surah'], o['ayah']) for o in occurrences}
        page = self._enrich_occurrence_page(occurrences[offset:offset + limit])
        return {
            'key': key,
            'label': label,
            'token_count': len(occurrences),
            'ayah_count': len(ayah_keys),
            'lemma_count': lemma_count or len(lemma_rows),
            'lemmas': lemma_rows,
            'lemma_filter': lemma_filter,
            'gloss_groups': gloss_groups,
            'gloss_group_filter': gloss_filter,
            'total_occurrences': len(occurrences),
            'offset': offset,
            'limit': limit,
            'occurrences': page,
        }

    def lemma_detail(
        self,
        key: str,
        *,
        gloss_group: str = '',
        limit: int = 100,
        offset: int = 0,
    ) -> dict:
        key = unquote(key)
        self._ensure_indexes()
        assert self._index_lemma is not None
        assert self._catalog_lemmas is not None
        occurrences = list(self._index_lemma.get(key, []))
        if not occurrences:
            raise KeyError(key)

        gloss_groups = gloss_groups_for_occurrences(occurrences)
        gloss_filter = gloss_group.strip()
        if gloss_filter:
            occurrences = [
                o for o in occurrences
                if gloss_group_key(o.get('id', '')) == gloss_filter
            ]

        root = ''
        pos = ''
        for item in self._catalog_lemmas:
            if item['key'] == key:
                root = item.get('root', '')
                pos = item.get('pos', '')
                break

        ayah_keys = {(o['surah'], o['ayah']) for o in occurrences}
        page = self._enrich_occurrence_page(occurrences[offset:offset + limit])
        return {
            'key': key,
            'label': key,
            'root': root,
            'root_label': root_label(root) if root else '',
            'pos': pos,
            'pos_label': self.pos_label(pos) if pos else '',
            'gloss_groups': gloss_groups,
            'gloss_group_filter': gloss_filter,
            'token_count': len(occurrences),
            'ayah_count': len(ayah_keys),
            'total_occurrences': len(occurrences),
            'offset': offset,
            'limit': limit,
            'occurrences': page,
        }

    def _ensure_meanings(self) -> None:
        if self._catalog_meanings is not None:
            return
        path = _corpus_path('catalog_meanings.json')
        if not os.path.isfile(path):
            self._catalog_meanings = []
            self._meanings_by_letter = {}
            self._index_meaning = {}
            return
        self._catalog_meanings = _load_json(path)
        letter_path = _corpus_path('meanings_by_letter.json')
        if os.path.isfile(letter_path):
            self._meanings_by_letter = _load_json(letter_path)
        else:
            self._meanings_by_letter = {}
        index_path = _corpus_path('index_meaning.json')
        if os.path.isfile(index_path):
            self._index_meaning = _load_json(index_path)
        else:
            self._index_meaning = {}

    def meaning_letters(self) -> list[dict]:
        self._ensure_stats()
        assert self._stats is not None
        letters = self._stats.get('meaning_letters')
        if letters:
            return letters
        self._ensure_meanings()
        assert self._meanings_by_letter is not None
        return [
            {'letter': letter, 'meaning_count': len(items)}
            for letter, items in sorted(self._meanings_by_letter.items())
        ]

    def meanings_for_letter(self, letter: str) -> list[dict]:
        letter = letter.strip().lower()
        if not letter:
            return []
        self._ensure_meanings()
        assert self._meanings_by_letter is not None
        return self._meanings_by_letter.get(letter, [])

    def list_meanings(
        self,
        *,
        q: str = '',
        limit: int = 50,
        offset: int = 0,
    ) -> dict:
        self._ensure_meanings()
        assert self._catalog_meanings is not None
        items = self._catalog_meanings
        query = q.strip().lower()
        if query:
            items = [
                i for i in items
                if query in i['key']
                or query in i['label'].lower()
                or any(query in v.lower() for v in i.get('variants', []))
            ]
        page = items[offset:offset + limit]
        return {
            'query': q,
            'total': len(items),
            'offset': offset,
            'limit': limit,
            'meanings': page,
        }

    def meaning_detail(self, key: str) -> dict:
        key = unquote(key).strip().lower()
        self._ensure_meanings()
        assert self._index_meaning is not None
        data = self._index_meaning.get(key)
        if not data:
            raise KeyError(key)
        return data

    def tokens_for_ayah(self, surah: int, ayah: int) -> dict[str, dict]:
        self._ensure_tokens()
        assert self._tokens is not None
        return self._tokens.get(f'{surah}|{ayah}', {})
