"""Build the semantic field of Quranic words: which words keep them company.

After the syntagmatic analysis of Toshihiko Izutsu, used by several papers in
processed/papers/: the words around a word show its meaning.

- companions: lemmas that share an ayah with the word more often than chance.
  Chance takes the length of each ayah into account, because in a long ayah any
  two words meet easily. Repeated ayahs (the refrain of surah 55) count once.
- phrases: neighbours in fixed grammatical patterns, read from word order and
  case. This is not a full syntactic analysis.

The number of links that chance alone would give is measured by shuffling the
words of the whole Quran, and stored in "meta".

Usage:
    python scripts/build_fields.py
"""

import json
import math
import os
import random
from collections import Counter, defaultdict
from itertools import combinations

from base import processed_path

MIN_AYAHS = 4       # a word in fewer ayahs says too little
MIN_TOGETHER = 3
MIN_SCORE = 10.83   # p < 0.001 for one pair
MAX_COMPANIONS, MAX_PHRASES, MAX_REFS = 20, 8, 5
SHUFFLES = 5

# Words that hold a sentence together; they say nothing about the word next to them.
GRAMMAR = set('كُلّ بَيْن بَعْد قَبْل عِنْد دُون غَيْر كانَ فَوْق تَحْت بَعْض مَع حَيْث لَيْسَ لَدُن أَيّ شَىْء عِند'.split())
TIME = set('يَوْم لَيْل نَهار أَبَد أَبَدًا'.split())  # in the accusative these say when, not what


def load(name: str):
    with open(processed_path(name), encoding='utf-8') as f:
        return json.load(f)


def expected(a: int, b: int, lengths: Counter, total: int) -> float:
    """Ayahs that two words with a and b occurrences would share by chance."""
    return sum(
        n * (1 - (1 - a / total) ** size) * (1 - (1 - b / total) ** size) for size, n in lengths.items()
    )


def score(together: int, chance: float) -> float:
    """How surprising the count is (Poisson log-likelihood ratio); 0 when below chance."""
    return 2 * (together * math.log(together / chance) - together + chance) if together > chance else 0.0


def count_links(ayahs: list[list[str]]) -> dict[tuple[str, str], tuple[int, float, float]]:
    """(a, b) -> ayahs together, chance, score, for the pairs that pass the thresholds."""
    lengths = Counter(len(words) for words in ayahs)
    total = sum(len(words) for words in ayahs)
    tokens = Counter(w for words in ayahs for w in words)
    in_ayahs = Counter(w for words in ayahs for w in set(words))
    together = Counter(
        pair for words in ayahs
        for pair in combinations(sorted(w for w in set(words) if in_ayahs[w] >= MIN_AYAHS), 2)
    )
    out = {}
    for (a, b), n in together.items():
        if n < MIN_TOGETHER:
            continue
        chance = expected(tokens[a], tokens[b], lengths, total)
        s = score(n, chance)
        if s >= MIN_SCORE:
            out[a, b] = (n, chance, s)
    return out


def segments(ayah: dict) -> list[dict]:
    """One row per word: the lemma of its stem with case, article, and what precedes it."""
    rows = []
    for w in ayah['words']:
        stem = next((s for s in w['segments'] if s['role'] == 'stem' and s['root'] and s['lemma'] not in GRAMMAR), None)
        tags = stem['features'].get('tags', '').split('|') if stem else []
        prefixes = [s['features'].get('tags', '').split('|')[0] for s in w['segments'] if s['role'] == 'prefix']
        rows.append({
            'pos': w['position'],
            'lemma': stem and stem['lemma'],
            'kind': stem and stem['pos'],
            'case': next((c for c in ('NOM', 'ACC', 'GEN') if c in tags), None),
            'tags': tags,
            'det': 'DET' in prefixes,
            'pre': [p for p in prefixes if p != 'DET'],
            'suffix': any(s['role'] == 'suffix' and s['pos'] == 'N' for s in w['segments']),
        })
    return rows


def phrases(rows: list[dict]):
    """(word, relation, neighbour, position) for neighbouring words in a clear pattern."""
    for x, y in zip(rows, rows[1:]):
        if not (x['lemma'] and y['lemma']):
            continue
        noun = x['kind'] == y['kind'] == 'N'
        if noun and 'ADJ' in y['tags'] and x['case'] == y['case'] and x['det'] == y['det'] and not y['pre']:
            yield x['lemma'], 'described_as', y['lemma'], x['pos']
            yield y['lemma'], 'describes', x['lemma'], x['pos']
        elif noun and y['case'] == 'GEN' and not (x['det'] or x['suffix'] or y['pre'] or 'INDEF' in x['tags'] or 'ADJ' in y['tags']):
            yield x['lemma'], 'of', y['lemma'], x['pos']
            yield y['lemma'], 'has', x['lemma'], x['pos']
        elif noun and y['pre'] == ['CONJ'] and x['case'] == y['case'] and x['lemma'] != y['lemma']:
            yield x['lemma'], 'and', y['lemma'], x['pos']
            yield y['lemma'], 'and', x['lemma'], x['pos']
        elif x['kind'] == 'V' and y['kind'] == 'N' and not y['pre'] and 'VOC' not in y['tags']:
            passive = 'PASS' in x['tags']
            if y['case'] == 'NOM' and not x['suffix']:
                yield y['lemma'], 'undergoes' if passive else 'does', x['lemma'], x['pos']
                yield x['lemma'], 'done_to' if passive else 'done_by', y['lemma'], x['pos']
            elif y['case'] == 'ACC' and not passive and y['lemma'] not in TIME:
                yield y['lemma'], 'undergoes', x['lemma'], x['pos']
                yield x['lemma'], 'done_to', y['lemma'], x['pos']


def main() -> None:
    trees = load('treebank/ayahs.json')
    places: dict[str, dict[str, int]] = defaultdict(dict)  # lemma -> ref -> first position
    info: dict[str, dict] = {}
    unique: dict[tuple, list[str]] = {}
    found: dict[str, dict[str, dict[str, list]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    for key, ayah in trees.items():
        ref = key.replace('|', ':')
        rows = segments(ayah)
        words = [r['lemma'] for r in rows if r['lemma']]
        unique.setdefault(tuple(w['ar'] for w in ayah['words']), words)
        for r in rows:
            if r['lemma']:
                places[r['lemma']].setdefault(ref, r['pos'])
        for word, relation, other, pos in phrases(rows):
            found[word][relation][other].append([ref, pos])
        for w in ayah['words']:
            for s in w['segments']:
                if s['role'] == 'stem' and s['root'] and s['lemma'] not in GRAMMAR:
                    info.setdefault(s['lemma'], {'root': s['root']})

    ayahs = list(unique.values())
    links = count_links(ayahs)
    rng = random.Random(1)
    pool = [w for words in ayahs for w in words]
    by_chance = []
    for _ in range(SHUFFLES):
        rng.shuffle(pool)
        it = iter(pool)
        by_chance.append(len(count_links([[next(it) for _ in words] for words in ayahs])))

    companions = defaultdict(list)
    for (a, b), (n, chance, s) in links.items():
        for word, other in ((a, b), (b, a)):
            companions[word].append((s, other, n / chance))

    out = {}
    for word in info:
        rows = []
        for s, other, lift in sorted(companions[word], key=lambda x: (-x[0], x[1]))[:MAX_COMPANIONS]:
            refs = [r for r in places[word] if r in places[other]]
            rows.append({
                'word': other, 'together': len(refs), 'times_chance': round(lift, 1), 'score': round(s, 1),
                'refs': [[r, places[word][r], places[other][r]] for r in
                         sorted(refs, key=lambda r: abs(places[word][r] - places[other][r]))[:MAX_REFS]],
            })
        entry = {
            'root': info[word]['root'],
            'ayahs': len(places[word]),
            'companions': rows,
            'companion_count': len(companions[word]),
            'phrases': {
                relation: [
                    {'word': other, 'count': len(at), 'refs': at[:MAX_REFS]}
                    for other, at in sorted(others.items(), key=lambda x: (-len(x[1]), x[0]))[:MAX_PHRASES]
                ]
                for relation, others in found[word].items()
            },
        }
        if rows or entry['phrases']:
            out[word] = entry

    meta = {
        'ayahs': len(ayahs), 'links': len(links), 'links_by_chance': round(sum(by_chance) / SHUFFLES),
        'min_ayahs': MIN_AYAHS, 'min_together': MIN_TOGETHER, 'min_score': MIN_SCORE,
    }
    os.makedirs(processed_path('fields'), exist_ok=True)
    with open(processed_path('fields/words.json'), 'w', encoding='utf-8') as f:
        json.dump({'meta': meta, 'words': out}, f, ensure_ascii=False, separators=(',', ':'))
    print(meta, f'{len(out)} words, {sum(bool(e["companions"]) for e in out.values())} with companions')


if __name__ == '__main__':
    main()
