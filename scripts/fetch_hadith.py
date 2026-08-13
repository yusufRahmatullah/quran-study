"""Fetch hadith data from gadingnst/hadith-api into processed/hadith/."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date

_dir = os.path.dirname(os.path.realpath(__file__))
if _dir not in sys.path:
    sys.path.insert(0, _dir)

from base import processed_path

SOURCE_REPO = 'gadingnst/hadith-api'
SOURCE_BRANCH = 'master'
SOURCE_BASE = (
    f'https://raw.githubusercontent.com/{SOURCE_REPO}/{SOURCE_BRANCH}/books'
)

BOOKS = [
    {
        'slug': 'bukhari',
        'name': 'Shahih Bukhari',
        'name_short': 'Bukhari',
        'file': 'bukhari.json',
    },
    {
        'slug': 'muslim',
        'name': 'Shahih Muslim',
        'name_short': 'Muslim',
        'file': 'muslim.json',
    },
    {
        'slug': 'abu-daud',
        'name': 'Sunan Abu Dawud',
        'name_short': 'Abu Dawud',
        'file': 'abu-daud.json',
    },
    {
        'slug': 'tirmidzi',
        'name': 'Sunan At-Tirmidzi',
        'name_short': 'Tirmidzi',
        'file': 'tirmidzi.json',
    },
    {
        'slug': 'nasai',
        'name': "Sunan An-Nasa'i",
        'name_short': "Nasa'i",
        'file': 'nasai.json',
    },
    {
        'slug': 'ibnu-majah',
        'name': 'Sunan Ibnu Majah',
        'name_short': 'Ibnu Majah',
        'file': 'ibnu-majah.json',
    },
    {
        'slug': 'ahmad',
        'name': 'Musnad Ahmad',
        'name_short': 'Ahmad',
        'file': 'ahmad.json',
    },
    {
        'slug': 'darimi',
        'name': 'Sunan Ad-Darimi',
        'name_short': 'Darimi',
        'file': 'darimi.json',
    },
    {
        'slug': 'malik',
        'name': 'Muwatta Malik',
        'name_short': 'Malik',
        'file': 'malik.json',
    },
]


def _hadith_dir() -> str:
    path = processed_path('hadith')
    os.makedirs(path, exist_ok=True)
    books = os.path.join(path, 'books')
    os.makedirs(books, exist_ok=True)
    return path


def _download(url: str) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': 'quran-tools-fetch'})
    with urllib.request.urlopen(req, timeout=120) as resp:
        return resp.read()


def _normalize_book(slug: str, rows: list[dict]) -> list[dict]:
    out: list[dict] = []
    for row in rows:
        number = int(row['number'])
        out.append({
            'book': slug,
            'number': number,
            'arab': row.get('arab', '') or '',
            'id': row.get('id', '') or '',
        })
    out.sort(key=lambda item: item['number'])
    return out


def main() -> None:
    root = _hadith_dir()
    books_dir = os.path.join(root, 'books')
    catalog: list[dict] = []
    total = 0

    for spec in BOOKS:
        slug = spec['slug']
        url = f'{SOURCE_BASE}/{spec["file"]}'
        print(f'downloading {slug} ...')
        try:
            raw = _download(url)
        except urllib.error.URLError as exc:
            print(f'failed to download {url}: {exc}', file=sys.stderr)
            sys.exit(1)

        rows = json.loads(raw.decode('utf-8'))
        if not isinstance(rows, list):
            print(f'unexpected format for {slug}', file=sys.stderr)
            sys.exit(1)

        normalized = _normalize_book(slug, rows)
        out_path = os.path.join(books_dir, f'{slug}.json')
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump(normalized, f, ensure_ascii=False, separators=(',', ':'))

        count = len(normalized)
        total += count
        catalog.append({
            'slug': slug,
            'name': spec['name'],
            'name_short': spec['name_short'],
            'count': count,
        })
        print(f'  wrote {count} hadith -> {out_path}')

    meta = {
        'source': {
            'name': SOURCE_REPO,
            'url': f'https://github.com/{SOURCE_REPO}',
            'branch': SOURCE_BRANCH,
            'license': 'MIT',
            'fetched': date.today().isoformat(),
        },
        'books': catalog,
        'total': total,
    }
    meta_path = os.path.join(root, 'meta.json')
    with open(meta_path, 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
        f.write('\n')
    print(f'wrote meta ({total} hadith) -> {meta_path}')


if __name__ == '__main__':
    main()
