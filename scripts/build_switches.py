"""Validate `processed/switches/switches.json` and build its per-ayah index.

`switches.json` is written by hand: ayahs that share a phrase but differ in one
word, or swap the order of two. This script checks every word position against
the corpus, every tafsir quote against `processed/tafsir/` and every paper claim
and book id, then writes `processed/switches/by_ayah.json`: `"surah:ayah" -> [switch id, ...]`.

Usage:
    python scripts/build_switches.py
"""

import json
from collections import defaultdict

from base import processed_path

TAFSIRS = ('jalalayn', 'muntakhab', 'mukhtashar', 'saadi')


def load(path: str):
    with open(processed_path(path), encoding='utf-8') as f:
        return json.load(f)


def flat(text: str) -> str:
    return ' '.join(text.split())


def main() -> None:
    data = load('switches/switches.json')
    switches = data['switches']
    books = {b['id'] for b in data['books']}
    tokens = load('corpus/tokens.json')
    tafsirs = {t: load(f'tafsir/{t}.json') for t in TAFSIRS}
    claims = {c['id'] for p in load('papers/papers.json')['papers'] for c in p['claims']}

    index = defaultdict(list)
    errors = []
    ids = [s['id'] for s in switches]
    if len(ids) != len(set(ids)):
        errors.append('duplicate switch id')
    for s in switches:
        for ayah in s['ayahs']:
            index[ayah['ref']].append(s['id'])
            words = tokens[ayah['ref'].replace(':', '|')]
            for w in ayah['words']:
                if words.get(str(w['pos']), {}).get('root') != w['root']:
                    errors.append(f'{s["id"]}: {ayah["ref"]} word {w["pos"]} is not {w["root"]}')
        for t in s['tafsir']:
            data = tafsirs[t['id']]
            texts = [flat(data['entries'][i]['text']) for i in data['by_ayah'][t['ayah']]]
            if not any(flat(t['quote']) in text for text in texts):
                errors.append(f'{s["id"]}: quote not in {t["id"]} {t["ayah"]}: {t["quote"]}')
        errors += [f'{s["id"]}: unknown claim {c}' for c in s['papers'] if c not in claims]
        errors += [f'{s["id"]}: unknown book {b["id"]}' for b in s.get('books', []) if b['id'] not in books]
    if errors:
        raise SystemExit('\n'.join(errors))

    order = sorted(index, key=lambda ref: tuple(map(int, ref.split(':'))))
    with open(processed_path('switches/by_ayah.json'), 'w', encoding='utf-8') as f:
        json.dump({ref: index[ref] for ref in order}, f, ensure_ascii=False, indent=1)
    print(f'{len(switches)} switches, {len(index)} ayahs')


if __name__ == '__main__':
    main()
