"""Build root/lemma indexes from Quranic Arabic Corpus morphology."""

from __future__ import annotations

import json
import os
import sys
from collections import Counter, defaultdict

_dir = os.path.dirname(os.path.realpath(__file__))
_pkg_root = os.path.dirname(_dir)
if _pkg_root not in sys.path:
    sys.path.insert(0, _pkg_root)
if _dir not in sys.path:
    sys.path.insert(0, _dir)

from base import ensure_file_exists, processed_path, raw_path
from quran.gloss_group import gloss_group_key


def _corpus_dir() -> str:
    path = processed_path('corpus')
    os.makedirs(path, exist_ok=True)
    return path


def _load_json(name: str) -> dict:
    path = processed_path(name)
    ensure_file_exists(path)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _parse_segment(pos: str, feats: str) -> dict:
    tags = feats.split('|')
    root = None
    lemma = None
    for tag in tags:
        if tag.startswith('ROOT:'):
            root = tag[5:]
        elif tag.startswith('LEM:'):
            lemma = tag[4:]
    return {
        'pos': pos,
        'root': root or None,
        'lemma': lemma or None,
        'is_pref': 'PREF' in tags,
        'is_suff': 'SUFF' in tags,
    }


def _merge_word(segments: list[dict]) -> dict:
    root = None
    lemma = None
    pos = None
    for seg in segments:
        if seg['root']:
            if not seg['is_pref'] and not seg['is_suff']:
                root = seg['root']
            elif not root:
                root = seg['root']
        if seg['lemma']:
            if not seg['is_pref'] and not seg['is_suff']:
                lemma = seg['lemma']
            elif not lemma:
                lemma = seg['lemma']
        if seg['pos'] and seg['pos'] != 'P' and not pos:
            pos = seg['pos']
    return {'root': root, 'lemma': lemma, 'pos': pos}


def _root_label(root: str) -> str:
    return '-'.join(root) if root else root


def _build_pos_labels() -> dict:
    terms_path = raw_path('corpus/morphology-terms-ar.json')
    if not os.path.isfile(terms_path):
        return {}
    with open(terms_path, encoding='utf-8') as f:
        terms = json.load(f)
    labels: dict[str, str] = {}
    for section in ('types', 'particles', 'noun_forms', 'noun_grammar', 'attrs'):
        for key, value in terms.get(section, {}).items():
            labels[key] = value
    return labels


def main() -> None:
    morph_path = raw_path('corpus/quran-morphology.txt')
    ensure_file_exists(morph_path)
    wbw = _load_json('wbw.json')

    grouped: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    with open(morph_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            loc, _ar, pos, feats = line.split('\t', 3)
            surah, ayah, word, _seg = loc.split(':')
            grouped[(surah, ayah, word)].append(_parse_segment(pos, feats))

    tokens: dict[str, dict[str, dict]] = {}
    index_root: dict[str, list[dict]] = defaultdict(list)
    index_lemma: dict[str, list[dict]] = defaultdict(list)
    root_counts: Counter[str] = Counter()
    root_ayahs: dict[str, set[tuple[int, int]]] = defaultdict(set)
    root_lemmas: dict[str, set[str]] = defaultdict(set)
    lemma_counts: Counter[str] = Counter()
    lemma_ayahs: dict[str, set[tuple[int, int]]] = defaultdict(set)
    lemma_roots: dict[str, str] = {}
    lemma_pos: dict[str, str] = {}
    lemma_labels: dict[str, str] = {}

    for (surah_s, ayah_s, word_s), segments in grouped.items():
        surah, ayah, position = int(surah_s), int(ayah_s), int(word_s)
        morph = _merge_word(segments)
        key = f'{surah}|{ayah}'
        wbw_words = wbw.get(key, [])
        wbw_word = next((w for w in wbw_words if w.get('position') == position), {})

        entry = {
            'position': position,
            'root': morph['root'],
            'lemma': morph['lemma'],
            'pos': morph['pos'],
            'ar': wbw_word.get('ar', ''),
            'id': wbw_word.get('id', ''),
            'en': wbw_word.get('en', ''),
            'translit': wbw_word.get('translit', ''),
        }
        tokens.setdefault(key, {})[str(position)] = {
            'root': entry['root'],
            'lemma': entry['lemma'],
            'pos': entry['pos'],
        }

        if not morph['root']:
            continue

        occ = {
            'surah': surah,
            'ayah': ayah,
            'position': position,
            'ar': entry['ar'],
            'lemma': morph['lemma'] or '',
            'pos': morph['pos'] or '',
            'id': entry['id'],
            'en': entry['en'],
            'translit': entry['translit'],
        }
        index_root[morph['root']].append(occ)
        root_counts[morph['root']] += 1
        root_ayahs[morph['root']].add((surah, ayah))
        if morph['lemma']:
            root_lemmas[morph['root']].add(morph['lemma'])
            index_lemma[morph['lemma']].append(occ)
            lemma_counts[morph['lemma']] += 1
            lemma_ayahs[morph['lemma']].add((surah, ayah))
            lemma_roots[morph['lemma']] = morph['root']
            lemma_pos[morph['lemma']] = morph['pos'] or ''
            lemma_labels[morph['lemma']] = morph['lemma']

    catalog_roots = []
    for root, count in root_counts.most_common():
        catalog_roots.append({
            'key': root,
            'label': _root_label(root),
            'token_count': count,
            'ayah_count': len(root_ayahs[root]),
            'lemma_count': len(root_lemmas[root]),
        })

    catalog_lemmas = []
    for lemma, count in lemma_counts.most_common():
        catalog_lemmas.append({
            'key': lemma,
            'label': lemma_labels[lemma],
            'root': lemma_roots[lemma],
            'pos': lemma_pos.get(lemma, ''),
            'token_count': count,
            'ayah_count': len(lemma_ayahs[lemma]),
        })

    _LETTER_ORDER = 'آأإابتثجحخدذرزسشصضطظعغفقكلمنهويى'

    def _letter_sort(ch: str) -> tuple[int, str]:
        try:
            return (_LETTER_ORDER.index(ch), ch)
        except ValueError:
            return (999, ch)

    roots_by_letter: dict[str, list[dict]] = defaultdict(list)
    for item in catalog_roots:
        letter = item['key'][0] if item['key'] else ''
        if letter:
            roots_by_letter[letter].append(item)
    for letter in roots_by_letter:
        roots_by_letter[letter].sort(key=lambda x: x['label'])

    letters = []
    for letter in sorted(roots_by_letter.keys(), key=_letter_sort):
        letters.append({
            'letter': letter,
            'root_count': len(roots_by_letter[letter]),
        })

    meaning_buckets: dict[str, dict] = defaultdict(lambda: {
        'token_count': 0,
        'ayahs': set(),
        'variants': Counter(),
        'roots': defaultdict(lambda: {
            'token_count': 0,
            'ayahs': set(),
            'variants': Counter(),
        }),
    })
    for root, occs in index_root.items():
        for occ in occs:
            gloss = occ.get('id') or ''
            mkey = gloss_group_key(gloss)
            if not mkey:
                continue
            bucket = meaning_buckets[mkey]
            ayah_key = (occ['surah'], occ['ayah'])
            bucket['token_count'] += 1
            bucket['ayahs'].add(ayah_key)
            if gloss:
                bucket['variants'][gloss] += 1
            root_row = bucket['roots'][root]
            root_row['token_count'] += 1
            root_row['ayahs'].add(ayah_key)
            if gloss:
                root_row['variants'][gloss] += 1

    catalog_meanings: list[dict] = []
    index_meaning: dict[str, dict] = {}
    meanings_by_letter: dict[str, list[dict]] = defaultdict(list)
    for mkey, bucket in meaning_buckets.items():
        label = bucket['variants'].most_common(1)[0][0] if bucket['variants'] else mkey
        variants = [g for g, _ in bucket['variants'].most_common(8)]
        roots = []
        for root, root_row in bucket['roots'].items():
            roots.append({
                'key': root,
                'label': _root_label(root),
                'token_count': root_row['token_count'],
                'ayah_count': len(root_row['ayahs']),
                'top_glosses': [g for g, _ in root_row['variants'].most_common(4)],
            })
        roots.sort(key=lambda x: (-x['token_count'], x['label']))
        catalog_meanings.append({
            'key': mkey,
            'label': label,
            'token_count': bucket['token_count'],
            'ayah_count': len(bucket['ayahs']),
            'root_count': len(roots),
            'variants': variants[:6],
        })
        index_meaning[mkey] = {
            'key': mkey,
            'label': label,
            'token_count': bucket['token_count'],
            'ayah_count': len(bucket['ayahs']),
            'variants': variants,
            'roots': roots,
        }
    catalog_meanings.sort(key=lambda x: (-x['token_count'], x['key']))

    for item in catalog_meanings:
        letter = item['key'][0].lower() if item['key'] else ''
        if not letter.isalpha():
            letter = '#'
        meanings_by_letter[letter].append(item)
    for letter in meanings_by_letter:
        meanings_by_letter[letter].sort(key=lambda x: (x['key'],))

    meaning_letters = []
    for letter in sorted(meanings_by_letter.keys()):
        meaning_letters.append({
            'letter': letter,
            'meaning_count': len(meanings_by_letter[letter]),
        })

    def _top_roots(n: int) -> list[dict]:
        return catalog_roots[:n]

    stats = {
        'source': 'Quranic Arabic Corpus v0.4 (Arabic morphology)',
        'attribution': 'https://corpus.quran.com',
        'global': {
            'word_tokens': len(grouped),
            'tokens_with_root': sum(root_counts.values()),
            'unique_roots': len(root_counts),
            'unique_lemmas': len(lemma_counts),
        },
        'top_roots': _top_roots(30),
        'letters': letters,
        'meaning_letters': meaning_letters,
        'unique_meanings': len(catalog_meanings),
    }

    out_dir = _corpus_dir()
    pos_labels = _build_pos_labels()
    paths = {
        'stats.json': stats,
        'catalog_roots.json': catalog_roots,
        'catalog_lemmas.json': catalog_lemmas,
        'roots_by_letter.json': dict(roots_by_letter),
        'tokens.json': tokens,
        'index_root.json': index_root,
        'index_lemma.json': index_lemma,
        'pos_labels.json': pos_labels,
        'catalog_meanings.json': catalog_meanings,
        'meanings_by_letter.json': dict(meanings_by_letter),
        'index_meaning.json': index_meaning,
    }
    for name, payload in paths.items():
        path = os.path.join(out_dir, name)
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
        print(f'wrote {path}')

    g = stats['global']
    print(
        f'  {g["tokens_with_root"]:,} rooted tokens, '
        f'{g["unique_roots"]:,} roots, {g["unique_lemmas"]:,} lemmas'
    )


if __name__ == '__main__':
    main()
