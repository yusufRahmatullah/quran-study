"""Download the 15-line layout of the 604-page Madani mushaf from quran.com.

Writes processed/page_lines.json: for each page, its lines in order. A line is
the surah title, the basmalah, or text. Text lines hold tokens: "s:a:p" is word
p of ayah s:a (the same position as in wbw.json), "s:a" is the ayah-end marker,
which can sit on the line after the ayah's last word. Lines missing from a page
are blank (only the short pages 1 and 2 have them).

Usage (from repo root):
    python3 scripts/fetch_page_lines.py
"""
from __future__ import annotations

import json
import logging
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from base import processed_path

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
OUTPUT = Path(processed_path('page_lines.json'))
PAGES = Path(processed_path('pages.json'))
WBW = Path(processed_path('wbw.json'))
BASE_URL = 'https://api.quran.com/api/v4/verses/by_page'
PAGE_COUNT = 604
LINES_PER_PAGE = 15
# Surahs whose start has no basmalah line: Al-Fatihah (the basmalah is ayah 1)
# and At-Tawbah.
NO_BASMALAH = {1, 9}


def download_page(page: int) -> list[dict]:
    # Do not ask for text_uthmani: with it, the API returns the wrong
    # page_number for some ayahs (e.g. 5:90 lands on page 122). The text comes
    # from wbw.json instead.
    params = urllib.parse.urlencode({
        'words': 'true',
        'word_fields': 'line_number,page_number',
        'mushaf': 1,
        'per_page': 50,
    })
    req = urllib.request.Request(
        f'{BASE_URL}/{page}?{params}',
        headers={'User-Agent': 'quran-study/1.0'},
    )
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                payload = json.load(resp)
            break
        except OSError:
            if attempt == 3:
                raise
            time.sleep(attempt)
    if (payload.get('pagination') or {}).get('next_page'):
        raise RuntimeError(f'page {page}: more than one API page of ayahs')
    logging.info('downloaded page %s', page)
    return payload['verses']


def build(verses_by_page: dict[int, list[dict]]) -> dict[str, list[dict]]:
    pages = json.loads(PAGES.read_text())
    wbw = json.loads(WBW.read_text())

    tokens: dict[tuple[int, int], list[str]] = defaultdict(list)
    first_line: dict[int, tuple[int, int]] = {}
    for page, verses in verses_by_page.items():
        expected = [f"{a['surah']}:{a['number_in_surah']}" for a in pages[str(page)]['ayah']]
        got = [v['verse_key'] for v in verses]
        if got != expected:
            raise RuntimeError(f'page {page}: ayahs {got} differ from pages.json')
        for verse in verses:
            surah, ayah = map(int, verse['verse_key'].split(':'))
            words = [w for w in verse['words'] if w['char_type_name'] == 'word']
            if len(words) != len(wbw[f'{surah}|{ayah}']):
                raise RuntimeError(f'{surah}:{ayah}: word count differs from wbw.json')
            for w in verse['words']:
                if w['page_number'] != page:
                    raise RuntimeError(f'{surah}:{ayah}: word on page {w["page_number"]}, not {page}')
                tok = f'{surah}:{ayah}' if w['char_type_name'] == 'end' else f'{surah}:{ayah}:{w["position"]}'
                tokens[(page, w['line_number'])].append(tok)
            if ayah == 1:
                first_line[surah] = (page, words[0]['line_number'])

    # Each surah start takes the blank lines right before it: title, then
    # basmalah. They can straddle two pages (title on line 15, basmalah on line 1).
    order = [(p, n) for p in range(1, PAGE_COUNT + 1) for n in range(1, LINES_PER_PAGE + 1)]
    index = {slot: i for i, slot in enumerate(order)}
    headers: dict[tuple[int, int], dict] = {}
    for surah, slot in first_line.items():
        kinds = ['surah'] if surah in NO_BASMALAH else ['surah', 'basmalah']
        i = index[slot] - len(kinds)
        for kind in kinds:
            if order[i] in tokens:
                raise RuntimeError(f'surah {surah}: no blank line for its {kind}')
            headers[order[i]] = {'type': kind, 'surah': surah}
            i += 1

    out: dict[str, list[dict]] = {}
    for page in range(1, PAGE_COUNT + 1):
        lines = []
        for n in range(1, LINES_PER_PAGE + 1):
            if (page, n) in tokens:
                lines.append({'line': n, 'type': 'text', 'tokens': tokens[(page, n)]})
            elif (page, n) in headers:
                lines.append({'line': n, **headers[(page, n)]})
            elif page > 2:
                raise RuntimeError(f'page {page} line {n}: blank line outside pages 1-2')
        out[str(page)] = lines
    return out


def main() -> None:
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(download_page, range(1, PAGE_COUNT + 1)))
    data = build(dict(zip(range(1, PAGE_COUNT + 1), results)))
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')
    logging.info('wrote %s', OUTPUT)


if __name__ == '__main__':
    main()
