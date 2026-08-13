"""Fetch word-by-word Quran data from Quran.com API v4.

Source: https://api.quran.com/api/v4/verses/by_chapter/:chapter
Stores merged ID + EN glosses per chapter under raw/wbw/.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from base import raw_path

BASE_URL = 'https://api.quran.com/api/v4/verses/by_chapter'
CHAPTER_COUNT = 114
PER_PAGE = 300
REQUEST_DELAY_SEC = 0.3
MAX_RETRIES = 3

RAW_DIR = os.path.join(os.path.dirname(raw_path('wbw')), 'wbw')


def _fetch_chapter(chapter: int, language: str) -> list[dict]:
    verses: list[dict] = []
    page = 1

    while True:
        params = urllib.parse.urlencode({
            'language': language,
            'words': 'true',
            'word_fields': 'text_uthmani',
            'per_page': PER_PAGE,
            'page': page,
        })
        url = f'{BASE_URL}/{chapter}?{params}'

        for attempt in range(1, MAX_RETRIES + 1):
            try:
                req = urllib.request.Request(
                    url,
                    headers={'User-Agent': 'quran-study/1.0'},
                )
                with urllib.request.urlopen(req, timeout=60) as resp:
                    payload = json.load(resp)
                break
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                if attempt == MAX_RETRIES:
                    raise RuntimeError(
                        f'chapter {chapter} ({language}) page {page}: {exc}'
                    ) from exc
                time.sleep(REQUEST_DELAY_SEC * attempt)

        verses.extend(payload.get('verses', []))
        pagination = payload.get('pagination') or {}
        if not pagination.get('next_page'):
            break
        page = pagination['next_page']
        time.sleep(REQUEST_DELAY_SEC)

    return verses


def _word_fields(word: dict) -> dict:
    translation = word.get('translation') or {}
    transliteration = word.get('transliteration') or {}
    return {
        'position': word['position'],
        'char_type': word.get('char_type_name', 'word'),
        'ar': word.get('text_uthmani') or word.get('text'),
        'translation': translation.get('text'),
        'transliteration': transliteration.get('text'),
    }


def _merge_chapter(chapter: int) -> dict:
    id_verses = _fetch_chapter(chapter, 'id')
    time.sleep(REQUEST_DELAY_SEC)
    en_verses = _fetch_chapter(chapter, 'en')

    if len(id_verses) != len(en_verses):
        raise RuntimeError(
            f'chapter {chapter}: verse count mismatch '
            f'(id={len(id_verses)}, en={len(en_verses)})'
        )

    merged_verses = []
    for id_verse, en_verse in zip(id_verses, en_verses):
        if id_verse['verse_key'] != en_verse['verse_key']:
            raise RuntimeError(
                f'chapter {chapter}: verse key mismatch '
                f'{id_verse["verse_key"]} vs {en_verse["verse_key"]}'
            )

        id_words = {
            w['position']: _word_fields(w)
            for w in id_verse.get('words', [])
        }
        en_words = {
            w['position']: _word_fields(w)
            for w in en_verse.get('words', [])
        }

        if id_words.keys() != en_words.keys():
            raise RuntimeError(
                f'chapter {chapter} {id_verse["verse_key"]}: '
                'word position mismatch between id and en'
            )

        words = []
        for position in sorted(id_words):
            id_word = id_words[position]
            en_word = en_words[position]
            words.append({
                'position': position,
                'char_type': id_word['char_type'],
                'ar': id_word['ar'],
                'transliteration': id_word['transliteration'],
                'id': id_word['translation'],
                'en': en_word['translation'],
            })

        surah, ayah = id_verse['verse_key'].split(':')
        merged_verses.append({
            'verse_key': id_verse['verse_key'],
            'surah': int(surah),
            'ayah': int(ayah),
            'words': words,
        })

    return {
        'chapter': chapter,
        'source': BASE_URL,
        'verses': merged_verses,
    }


def main() -> None:
    os.makedirs(RAW_DIR, exist_ok=True)

    chapters = range(1, CHAPTER_COUNT + 1)
    if len(sys.argv) > 1:
        chapters = [int(arg) for arg in sys.argv[1:]]

    for chapter in chapters:
        out_path = os.path.join(RAW_DIR, f'{chapter:03d}.json')
        print(f'fetching chapter {chapter}...', flush=True)
        data = _merge_chapter(chapter)
        with open(out_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        time.sleep(REQUEST_DELAY_SEC)

    print(f'done. saved {len(chapters)} file(s) to {RAW_DIR}')


if __name__ == '__main__':
    main()
