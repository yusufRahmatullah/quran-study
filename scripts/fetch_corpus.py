"""Fetch Quranic Arabic Corpus morphology (Arabic script).

Source: mustafa0x/quran-morphology (derived from corpus.quran.com v0.4, GNU GPL).
Official download: https://corpus.quran.com/download/
"""

from __future__ import annotations

import os
import sys
import urllib.error
import urllib.request

from base import raw_path

URL = (
    'https://raw.githubusercontent.com/mustafa0x/quran-morphology/master/'
    'quran-morphology.txt'
)
TERMS_URL = (
    'https://raw.githubusercontent.com/mustafa0x/quran-morphology/master/'
    'morphology-terms-ar.json'
)
RAW_PATH = raw_path('corpus/quran-morphology.txt')
TERMS_PATH = raw_path('corpus/morphology-terms-ar.json')


def _fetch(url: str, dest: str) -> None:
    print(f'fetching {url}')
    req = urllib.request.Request(url, headers={'User-Agent': 'quran-study/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = resp.read()
    except urllib.error.URLError as exc:
        print(f'fetch failed: {exc}', file=sys.stderr)
        sys.exit(1)
    with open(dest, 'wb') as f:
        f.write(data)
    print(f'wrote {dest} ({len(data):,} bytes)')


def main() -> None:
    os.makedirs(os.path.dirname(RAW_PATH), exist_ok=True)
    if os.path.isfile(RAW_PATH):
        print(f'already exists: {RAW_PATH}')
    else:
        _fetch(URL, RAW_PATH)

    if os.path.isfile(TERMS_PATH):
        print(f'already exists: {TERMS_PATH}')
    else:
        _fetch(TERMS_URL, TERMS_PATH)

    if os.path.isfile(RAW_PATH) and os.path.isfile(TERMS_PATH):
        print('corpus raw files ready')
    else:
        print('run again if any fetch was skipped', file=sys.stderr)


if __name__ == '__main__':
    main()
