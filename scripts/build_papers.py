"""Validate `processed/papers/papers.json` and build its per-ayah index.

`papers.json` is written by hand (own-words summaries of papers, each claim
with a PDF page and a short verbatim quote). This script checks every ayah ref
and claim id, then writes `processed/papers/by_ayah.json`:
`"surah:ayah" -> [claim id, ...]`.

Usage:
    python scripts/build_papers.py
"""

import json
from collections import defaultdict

from base import processed_path


def expand(ref: str) -> list[tuple[int, int]]:
    """'24:35' or '3:190-191' -> [(surah, ayah), ...]"""
    surah, ayahs = ref.split(':')
    first, _, last = ayahs.partition('-')
    return [(int(surah), a) for a in range(int(first), int(last or first) + 1)]


def main() -> None:
    with open(processed_path('ayah.json'), encoding='utf-8') as f:
        valid = {tuple(v) for v in json.load(f).values()}
    with open(processed_path('papers/papers.json'), encoding='utf-8') as f:
        data = json.load(f)

    def refs(owner: str, items: list[str]) -> list[tuple[int, int]]:
        out = [pair for ref in items for pair in expand(ref)]
        bad = [p for p in out if p not in valid]
        if not out and items or bad:
            raise SystemExit(f'{owner}: invalid ayah refs {items}')
        return out

    index = defaultdict(list)
    ids = set()
    for paper in data['papers']:
        for claim in paper['claims']:
            if claim['id'] in ids:
                raise SystemExit(f'duplicate claim id {claim["id"]}')
            ids.add(claim['id'])
            for pair in refs(claim['id'], claim['ayahs']):
                index[pair].append(claim['id'])
    for comp in data['comparisons']:
        refs(comp['topic'], comp['ayahs'])
        missing = set(comp['claims']) - ids
        if missing:
            raise SystemExit(f'{comp["topic"]}: unknown claims {sorted(missing)}')

    by_ayah = {f'{s}:{a}': index[s, a] for s, a in sorted(index)}
    with open(processed_path('papers/by_ayah.json'), 'w', encoding='utf-8') as f:
        json.dump(by_ayah, f, ensure_ascii=False, indent=1)
    print(f'{len(data["papers"])} papers, {len(ids)} claims, {len(by_ayah)} ayahs')


if __name__ == '__main__':
    main()
