"""Download mushaf page → ayah mapping from alquran.cloud (604 pages).

Usage (from repo root):
    python3 scripts/fetch_pages.py
"""
from __future__ import annotations

import json
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from base import processed_path

logging.basicConfig(level=logging.INFO, format='%(levelname)s - %(message)s')
OUTPUT = Path(processed_path('pages.json'))


def download_page(page: int) -> dict:
    logging.info('downloading page %s', page)
    time.sleep(0.2)
    resp = requests.get(f'https://api.alquran.cloud/v1/page/{page}', timeout=60)
    resp.raise_for_status()
    data = resp.json()['data']
    list_ayah = []
    juz: set[int] = set()
    for ayah in data['ayahs']:
        list_ayah.append({
            'number': ayah['number'],
            'surah': ayah['surah']['number'],
            'number_in_surah': ayah['numberInSurah'],
            'juz': ayah['juz'],
            'manzil': ayah['manzil'],
            'ruku': ayah['ruku'],
            'sajda': ayah['sajda'],
            'hizb_quarter': ayah['hizbQuarter'],
        })
        juz.add(ayah['juz'])
    return {
        'page': data['number'],
        'ayah': list_ayah,
        'juz': sorted(juz),
    }


def main() -> None:
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(download_page, range(1, 605)))
    data = {str(row['page']): row for row in results}
    OUTPUT.write_text(json.dumps(data, indent=2) + '\n')
    logging.info('wrote %s', OUTPUT)


if __name__ == '__main__':
    main()
