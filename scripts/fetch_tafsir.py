"""Build processed/tafsir/*.json: four Indonesian tafsirs in one shape.

- jalalayn, muntakhab: from the Tanzil files already in raw/
- mukhtashar: downloaded from the QuranEnc API
- saadi: parsed from the QuranEnc web pages (the API returns nothing for it)

One entry can explain several ayahs, so read a tafsir through `by_ayah`:
`"s:a" -> [index into entries, ...]`. The words are kept exactly as published:
the QuranEnc terms (see NOTICE) do not allow changes.

Usage (from repo root):
    python3 scripts/fetch_tafsir.py
"""
from __future__ import annotations

import html
import json
import re
import time
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from base import processed_path, raw_path

OUTPUT = Path(processed_path('tafsir'))
API_URL = 'https://quranenc.com/api/v1/translation/sura/indonesian_mokhtasar'
SAADI_URL = 'https://quranenc.com/id/browse/indonesian_saadi'

CARD = re.compile(
    r'<article class="vrs tfs__card"[^>]*?data-from="(\d+)" data-to="(\d+)"[^>]*>(.*?)</article>', re.S)
PASSAGE = re.compile(r'<p class="tfs__passage-tr"[^>]*>(.*?)</p>', re.S)
ITEM = re.compile(
    r'<div class="tfs__item tfs__item--(verse|note)"(?: data-aya="(\d+)")?>'
    r'.*?<div class="tfs__text"[^>]*>(.*?)</div>', re.S)
VERSION = re.compile(r'\bV\d+\.\d+\.\d+\b')
# An As-Sa'di item starts with the ayahs it explains: "(5)" or "(5-7)".
ITEM_RANGE = re.compile(r'\((\d+)(?:\s*[-–]\s*(\d+))?\)')
MUNTAKHAB_INTRO = re.compile(r'\[\[(.*?)\]\]\s*', re.S)


def download(url: str) -> str:
    req = urllib.request.Request(url, headers={'User-Agent': 'quran-study/1.0'})
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return resp.read().decode('utf-8')
        except OSError:
            if attempt == 3:
                raise
            time.sleep(attempt)


def download_surahs(url: str) -> list[str]:
    with ThreadPoolExecutor(4) as pool:
        return list(pool.map(lambda s: download(f'{url}/{s}'), range(1, 115)))


def entry(surah: int, first: int, last: int, text: str, **extra) -> dict:
    return {'surah': surah, 'from': first, 'to': last, 'text': text, **extra}


def tanzil_entries(file: str) -> list[dict]:
    out = []
    for line in Path(raw_path(file)).read_text(encoding='utf-8').splitlines():
        if line and not line.startswith('#'):
            surah, ayah, text = line.split('|', 2)
            out.append(entry(int(surah), int(ayah), int(ayah), text))
    return out


def split_intros(entries: list[dict]) -> dict[str, str]:
    """Move the surah intro out of the ayah text; some ayahs repeat it."""
    intros = {}
    for e in entries:
        match = MUNTAKHAB_INTRO.match(e['text'])
        if match:
            intros.setdefault(str(e['surah']), match.group(1))
            e['text'] = e['text'][match.end():]
    return intros


def mukhtashar_entries() -> list[dict]:
    return [
        entry(int(r['sura']), int(r['aya']), int(r['aya']), r['translation'])
        for body in download_surahs(API_URL)
        for r in json.loads(body)['result']
    ]


def clean(fragment: str) -> str:
    return html.unescape(re.sub(r'<br\s*/?>', '\n', fragment)).strip()


def saadi() -> tuple[list[dict], list[dict], str]:
    entries, passages, versions = [], [], set()
    for surah, page in enumerate(download_surahs(SAADI_URL), 1):
        versions.add(VERSION.search(page).group())
        for first, last, body in CARD.findall(page):
            first, last = int(first), int(last)
            for text in PASSAGE.findall(body):
                passages.append(entry(surah, first, last, clean(text)))
            items = ITEM.findall(body)
            if len(items) != body.count('class="tfs__item '):
                raise SystemExit(f'saadi {surah}:{first}: page layout changed')
            for kind, ayah, text in items:
                text = clean(text)
                if kind == 'note':
                    entries.append(entry(surah, first, last, text, note=True))
                    continue
                match = ITEM_RANGE.match(text)
                a, b = (int(match[1]), int(match[2] or match[1])) if match else (int(ayah),) * 2
                entries.append(entry(surah, min(a, int(ayah)), max(b, int(ayah)), text))
    if len(versions) != 1:
        raise SystemExit(f'saadi: mixed versions {versions}')
    return entries, passages, versions.pop()


def index_ayahs(entries: list[dict], ayahs: list[tuple[int, int]]) -> tuple[dict, list[str]]:
    """Map every ayah to its entries.

    An ayah that no entry names gets the closest entry before it in the same
    surah (or the first one after it), and is listed as `inferred`.
    """
    index = defaultdict(list)
    main = defaultdict(list)
    for i, e in enumerate(entries):
        for ayah in range(max(e['from'], 1), e['to'] + 1):
            index[e['surah'], ayah].append(i)
        if not e.get('note'):
            main[e['surah']].append(i)
    unknown = set(index) - set(ayahs)
    if unknown:
        raise SystemExit(f'unknown ayahs {sorted(unknown)}')
    named = {(e['surah'], a) for e in entries if not e.get('note')
             for a in range(e['from'], e['to'] + 1)}
    inferred = [key for key in ayahs if key not in named]
    for surah, ayah in inferred:
        before = [i for i in main[surah] if entries[i]['to'] < ayah]
        nearest = max(before, key=lambda i: entries[i]['to']) if before else main[surah][0]
        index[surah, ayah] = sorted({nearest, *index[surah, ayah]})
    return ({f'{s}:{a}': index[s, a] for s, a in ayahs},
            [f'{s}:{a}' for s, a in inferred])


def write(tafsir_id: str, meta: dict, entries: list[dict], ayahs: list[tuple[int, int]], **extra) -> None:
    empty = [f"{e['surah']}:{e['from']}" for e in entries if not e['text']]
    if empty:
        raise SystemExit(f'{tafsir_id}: empty text at {empty}')
    by_ayah, inferred = index_ayahs(entries, ayahs)
    data = {'id': tafsir_id, **meta, 'lang': 'id', **extra,
            'inferred': inferred, 'entries': entries, 'by_ayah': by_ayah}
    with open(OUTPUT / f'{tafsir_id}.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f'{tafsir_id}: {len(entries)} entries, {len(by_ayah)} ayahs, {len(inferred)} inferred')


def main() -> None:
    with open(processed_path('ayah.json'), encoding='utf-8') as f:
        ayahs = sorted(tuple(v) for v in json.load(f).values())
    OUTPUT.mkdir(exist_ok=True)

    write('jalalayn', {
        'title': 'Tafsir Jalalayn',
        'author': 'Jalaluddin al-Mahalli, Jalaluddin as-Suyuthi',
        'source': 'Tanzil.net', 'url': 'https://tanzil.net/trans/', 'version': '2012-07-27',
    }, tanzil_entries('id.jalalayn.txt'), ayahs)

    entries = tanzil_entries('id.muntakhab.txt')
    intros = split_intros(entries)
    write('muntakhab', {
        'title': 'Tafsir Al-Muntakhab',
        'author': 'Muhammad Quraish Shihab et al. (translator)',
        'source': 'Tanzil.net', 'url': 'https://tanzil.net/trans/', 'version': '2011-04-28',
    }, entries, ayahs, surah_intro=intros)

    write('mukhtashar', {
        'title': 'Al-Mukhtashar fi Tafsir Al-Quran Al-Karim',
        'author': 'Tafsir Center for Quranic Studies',
        'source': 'QuranEnc.com', 'url': 'https://quranenc.com/id/browse/indonesian_mokhtasar',
        'version': 'V1.0.0',
    }, mukhtashar_entries(), ayahs)

    entries, passages, version = saadi()
    write('saadi', {
        'title': "Tafsir As-Sa'di",
        'author': "Abdurrahman bin Nashir as-Sa'di",
        'source': 'QuranEnc.com', 'url': SAADI_URL, 'version': version,
    }, entries, ayahs, passages=passages)


if __name__ == '__main__':
    main()
