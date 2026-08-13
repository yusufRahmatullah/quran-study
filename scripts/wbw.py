"""Process raw word-by-word data into pipe-delimited text and JSON lookup."""

import glob
import json
import os
import sys

from base import processed_path, raw_path

RAW_DIR = os.path.join(os.path.dirname(raw_path('wbw')), 'wbw')


def _load_chapters() -> list[dict]:
    paths = sorted(glob.glob(os.path.join(RAW_DIR, '*.json')))
    if not paths:
        print(f'no files in "{RAW_DIR}" — run scripts/fetch_wbw.py first')
        sys.exit(1)

    chapters = []
    for path in paths:
        with open(path, encoding='utf-8') as f:
            chapters.append(json.load(f))
    return chapters


def _iter_words(chapters: list[dict]):
    for chapter in chapters:
        for verse in chapter['verses']:
            surah = verse['surah']
            ayah = verse['ayah']
            for word in verse['words']:
                if word.get('char_type') == 'end':
                    continue
                yield surah, ayah, word


def main() -> None:
    chapters = _load_chapters()

    ar_lines: list[str] = []
    id_lines: list[str] = []
    en_lines: list[str] = []
    translit_lines: list[str] = []
    lookup: dict[str, list[dict]] = {}

    for surah, ayah, word in _iter_words(chapters):
        position = word['position']
        key = f'{surah}|{ayah}'
        line_head = f'{surah}|{ayah}|{position}'

        ar_text = word.get('ar') or ''
        id_text = word.get('id') or ''
        en_text = word.get('en') or ''
        translit = word.get('transliteration') or ''

        ar_lines.append(f'{line_head}|{ar_text}')
        id_lines.append(f'{line_head}|{id_text}')
        en_lines.append(f'{line_head}|{en_text}')
        translit_lines.append(f'{line_head}|{translit}')

        lookup.setdefault(key, []).append({
            'position': position,
            'ar': ar_text,
            'id': id_text,
            'en': en_text,
            'translit': translit,
        })

    outputs = {
        processed_path('wbw_ar.txt'): ar_lines,
        processed_path('wbw_id.txt'): id_lines,
        processed_path('wbw_en.txt'): en_lines,
        processed_path('wbw_translit.txt'): translit_lines,
    }
    for path, lines in outputs.items():
        with open(path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines))

    with open(processed_path('wbw.json'), 'w', encoding='utf-8') as f:
        json.dump(lookup, f, ensure_ascii=False, indent=2)

    word_count = len(id_lines)
    ayah_count = len(lookup)
    print(f'done. {word_count} words across {ayah_count} ayahs')


if __name__ == '__main__':
    main()
