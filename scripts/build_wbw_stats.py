"""Build WBW word indexes and Quran statistics from wbw.json."""

from __future__ import annotations

import json
import os
import sys
from collections import Counter, defaultdict

_dir = os.path.dirname(os.path.realpath(__file__))
if _dir not in sys.path:
    sys.path.insert(0, _dir)

from base import ensure_file_exists, processed_path

# Allow importing quran package when run as script.
_pkg_root = os.path.dirname(_dir)
if _pkg_root not in sys.path:
    sys.path.insert(0, _pkg_root)

from quran.ar_norm import normalize_ar

_FIELDS = ('ar', 'ar_norm', 'id', 'en')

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
    'on', 'or', 'what', 'when', 'indeed', 'those', 'who', 'except', '(is)',
    'are', 'was', 'were', 'be', 'by', 'an', 'a', 'at', 'as', 'their', 'they',
    'them', 'you', 'your', 'he', 'she', 'it', 'his', 'her', 'its', 'our',
    'we', 'us', 'but', 'if', 'then', 'so', 'no', 'all', 'any', 'can', 'will',
    'would', 'which', 'this', 'these', 'there', 'into', 'than', 'also',
    'and not', '(of)', '(the)', '(in)', '(to)', '(is)', '(are)', '(be)',
})


def _wbw_dir() -> str:
    path = processed_path('wbw')
    os.makedirs(path, exist_ok=True)
    return path


def _key_id(text: str) -> str:
    return ' '.join(text.lower().split())


def _key_en(text: str) -> str:
    return ' '.join(text.lower().split())


def _key_ar(text: str) -> str:
    return text.strip()


def _strip_diacritics_for_count(text: str) -> str:
    return normalize_ar(text)


def _load_json(name: str) -> dict:
    path = processed_path(name)
    ensure_file_exists(path)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def main() -> None:
    wbw = _load_json('wbw.json')
    quran = _load_json('quran.json')

    indexes: dict[str, dict[str, list[dict]]] = {f: defaultdict(list) for f in _FIELDS}
    token_counts: dict[str, Counter[str]] = {f: Counter() for f in _FIELDS}
    ayah_sets: dict[str, dict[str, set[tuple[int, int]]]] = {
        f: defaultdict(set) for f in _FIELDS
    }
    labels: dict[str, dict[str, str]] = {f: {} for f in _FIELDS}

    surah_stats: dict[int, dict] = {}
    ayah_word_counts: list[int] = []
    longest_ayah: dict = {'surah': 1, 'ayah': 1, 'words': 0}
    shortest_ayah: dict = {'surah': 1, 'ayah': 1, 'words': 999}

    total_chars = 0
    total_chars_no_diac = 0

    for surah_s, ayahs in quran.items():
        surah = int(surah_s)
        surah_stats[surah] = {
            'surah': surah,
            'ayah_count': len(ayahs),
            'word_tokens': 0,
            'unique_ar': set(),
            'unique_ar_norm': set(),
            'chars': 0,
            'chars_no_diac': 0,
        }
        for ayah_s, data in ayahs.items():
            text = data.get('text', '')
            total_chars += len(text)
            no_diac = _strip_diacritics_for_count(text)
            total_chars_no_diac += len(no_diac)
            surah_stats[surah]['chars'] += len(text)
            surah_stats[surah]['chars_no_diac'] += len(no_diac)

    for key, words in wbw.items():
        surah_s, ayah_s = key.split('|', 1)
        surah, ayah = int(surah_s), int(ayah_s)
        n_words = len(words)
        ayah_word_counts.append(n_words)
        surah_stats[surah]['word_tokens'] += n_words

        if n_words > longest_ayah['words']:
            longest_ayah = {'surah': surah, 'ayah': ayah, 'words': n_words}
        if n_words < shortest_ayah['words']:
            shortest_ayah = {'surah': surah, 'ayah': ayah, 'words': n_words}

        for word in words:
            ar = word.get('ar', '')
            id_gloss = word.get('id', '')
            en_gloss = word.get('en', '')
            pos = word.get('position', 0)
            ar_norm = normalize_ar(ar) if ar else ''

            if ar:
                surah_stats[surah]['unique_ar'].add(ar)
            if ar_norm:
                surah_stats[surah]['unique_ar_norm'].add(ar_norm)

            field_values = {
                'ar': (_key_ar(ar), ar) if ar else None,
                'ar_norm': (ar_norm, ar_norm) if ar_norm else None,
                'id': (_key_id(id_gloss), id_gloss.strip()) if id_gloss else None,
                'en': (_key_en(en_gloss), en_gloss.strip()) if en_gloss else None,
            }

            occ = {
                'surah': surah,
                'ayah': ayah,
                'position': pos,
                'ar': ar,
                'id': id_gloss,
                'en': en_gloss,
                'translit': word.get('translit', ''),
            }

            for field, pair in field_values.items():
                if not pair:
                    continue
                wkey, label = pair
                if not wkey:
                    continue
                indexes[field][wkey].append(occ)
                token_counts[field][wkey] += 1
                ayah_sets[field][wkey].add((surah, ayah))
                if wkey not in labels[field]:
                    labels[field][wkey] = label

    def _catalog(field: str) -> list[dict]:
        items = []
        for wkey, count in token_counts[field].items():
            ayah_count = len(ayah_sets[field][wkey])
            items.append({
                'key': wkey,
                'label': labels[field].get(wkey, wkey),
                'token_count': count,
                'ayah_count': ayah_count,
            })
        items.sort(key=lambda x: (-x['token_count'], x['label']))
        return items

    def _top(field: str, n: int, *, content_only: bool = False) -> list[dict]:
        stop = _ID_STOP if field == 'id' else _EN_STOP if field == 'en' else frozenset()
        items = _catalog(field)
        if content_only:
            items = [i for i in items if i['key'] not in stop and len(i['key']) > 1]
        return items[:n]

    surah_rows = []
    for surah in range(1, 115):
        row = surah_stats.get(surah, {})
        surah_rows.append({
            'surah': surah,
            'ayah_count': row.get('ayah_count', 0),
            'word_tokens': row.get('word_tokens', 0),
            'unique_ar': len(row.get('unique_ar', set())),
            'unique_ar_norm': len(row.get('unique_ar_norm', set())),
            'chars': row.get('chars', 0),
            'chars_no_diac': row.get('chars_no_diac', 0),
            'avg_words_per_ayah': round(
                row.get('word_tokens', 0) / max(row.get('ayah_count', 1), 1), 1,
            ),
        })

    stats = {
        'global': {
            'surah_count': 114,
            'ayah_count': len(wbw),
            'word_tokens': sum(ayah_word_counts),
            'unique_ar': len(indexes['ar']),
            'unique_ar_norm': len(indexes['ar_norm']),
            'unique_id_gloss': len(indexes['id']),
            'unique_en_gloss': len(indexes['en']),
            'chars_ar': total_chars,
            'chars_ar_no_diacritics': total_chars_no_diac,
            'avg_words_per_ayah': round(sum(ayah_word_counts) / len(ayah_word_counts), 1),
            'min_words_per_ayah': min(ayah_word_counts),
            'max_words_per_ayah': max(ayah_word_counts),
            'longest_ayah': longest_ayah,
            'shortest_ayah': shortest_ayah,
        },
        'surahs': surah_rows,
        'top_words': {
            'ar_norm': _top('ar_norm', 30),
            'id': _top('id', 30),
            'id_content': _top('id', 30, content_only=True),
            'en': _top('en', 30),
            'en_content': _top('en', 30, content_only=True),
        },
    }

    catalog = {field: _catalog(field) for field in _FIELDS}

    out_dir = _wbw_dir()
    stats_path = os.path.join(out_dir, 'stats.json')
    catalog_path = os.path.join(out_dir, 'catalog.json')

    with open(stats_path, 'w', encoding='utf-8') as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)

    with open(catalog_path, 'w', encoding='utf-8') as f:
        json.dump(catalog, f, ensure_ascii=False, separators=(',', ':'))

    for field in _FIELDS:
        index_path = os.path.join(out_dir, f'index_{field}.json')
        with open(index_path, 'w', encoding='utf-8') as f:
            json.dump(indexes[field], f, ensure_ascii=False, separators=(',', ':'))

    print(f'wrote {stats_path}')
    print(f'wrote {catalog_path}')
    for field in _FIELDS:
        print(f'  index_{field}.json: {len(indexes[field]):,} keys')
    g = stats['global']
    print(f'  {g["word_tokens"]:,} tokens, {g["unique_ar_norm"]:,} unique ar_norm')


if __name__ == '__main__':
    main()
