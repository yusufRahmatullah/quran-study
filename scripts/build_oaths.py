"""Validate `processed/oaths/oaths.json` and build its per-ayah index.

`oaths.json` is written by hand: every oath in the Quran, what it swears by and
the statement it supports. This script checks the words, tafsir quotes and paper
claim ids, and that no oath particle in the corpus is missing from the list. It
writes `processed/oaths/by_ayah.json`: `"surah:ayah" -> [oath id, ...]`.

Usage:
    python scripts/build_oaths.py
"""

import json
from collections import defaultdict

from base import processed_path, raw_path
from build_switches import TAFSIRS, flat, load

SPEAKERS = ('allah', 'prophet')
KINDS = ('allah', 'quran', 'angel', 'sky', 'time', 'place', 'nature', 'human', 'other')
TOPICS = ('tawhid', 'messenger', 'quran', 'reckoning', 'human', 'other', None)


def corpus_oaths() -> set[str]:
    """`s:a:word` of the oath letters wa/ta, and `s:a` of the verb "I swear"."""
    refs = set()
    with open(raw_path('corpus/quran-morphology.txt'), encoding='utf-8') as f:
        for line in f:
            loc, _, pos, tags = line.rstrip('\n').split('\t')
            surah, ayah, word, _ = loc.split(':')
            if pos == 'P' and tags in ('P|PREF|LEM:و', 'P|PREF|LEM:ت'):
                refs.add(f'{surah}:{ayah}:{word}')
            elif 'ROOT:قسم' in tags and '|1S' in tags:
                refs.add(f'{surah}:{ayah}')
    return refs


def main() -> None:
    data = load('oaths/oaths.json')
    oaths = data['oaths']
    tokens = load('corpus/tokens.json')
    tafsirs = {t: load(f'tafsir/{t}.json') for t in TAFSIRS}
    claims = {c['id'] for p in load('papers/papers.json')['papers'] for c in p['claims']}

    index = defaultdict(list)
    errors = []
    ids = {o['id'] for o in oaths}
    if len(ids) != len(oaths):
        errors.append('duplicate oath id')
    errors += [f'pattern: unknown oath {i}' for p in data['patterns'] for i in p['oaths'] if i not in ids]
    for o in oaths:
        refs = [x['ref'] for x in o['objects']] + o['answer']['ayahs']
        for ref in dict.fromkeys(refs):
            index[ref].append(o['id'])
            if ref.replace(':', '|') not in tokens:
                errors.append(f'{o["id"]}: no such ayah {ref}')
        for x in o['objects']:
            word = tokens[x['ref'].replace(':', '|')].get(str(x['pos']), {})
            if word.get('root') != x['root']:
                errors.append(f'{o["id"]}: {x["ref"]} word {x["pos"]} is not {x["root"]}')
            if x['kind'] not in KINDS:
                errors.append(f'{o["id"]}: unknown kind {x["kind"]}')
        if o['topic'] not in TOPICS or (o['topic'] and o['speaker'] not in SPEAKERS):
            errors.append(f'{o["id"]}: wrong topic {o["topic"]}')
        for t in o['tafsir']:
            tafsir = tafsirs[t['id']]
            texts = [flat(tafsir['entries'][i]['text']) for i in tafsir['by_ayah'][t['ayah']]]
            if not any(flat(t['quote']) in text for text in texts):
                errors.append(f'{o["id"]}: quote not in {t["id"]} {t["ayah"]}: {t["quote"]}')
        errors += [f'{o["id"]}: unknown claim {c}' for c in o['papers'] if c not in claims]
    objects = [x for o in oaths for x in o['objects']]
    sworn = {x['ref'] for x in objects} | {f'{x["ref"]}:{x["pos"]}' for x in objects}
    errors += [f'oath not listed: {ref}' for ref in sorted(corpus_oaths() - sworn)]
    if errors:
        raise SystemExit('\n'.join(errors))

    order = sorted(index, key=lambda ref: tuple(map(int, ref.split(':'))))
    with open(processed_path('oaths/by_ayah.json'), 'w', encoding='utf-8') as f:
        json.dump({ref: index[ref] for ref in order}, f, ensure_ascii=False, indent=1)
    print(f'{len(oaths)} oaths, {len(index)} ayahs')


if __name__ == '__main__':
    main()
