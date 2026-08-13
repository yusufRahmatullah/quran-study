"""Build per-ayah morphology trees from corpus morphology + WBW."""

from __future__ import annotations

import json
import os
import sys
from collections import defaultdict

_dir = os.path.dirname(os.path.realpath(__file__))
if _dir not in sys.path:
    sys.path.insert(0, _dir)

from base import ensure_file_exists, processed_path, raw_path


def _load_json(path: str) -> dict:
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _parse_feats(feats: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in feats.split('|'):
        if ':' in part:
            key, val = part.split(':', 1)
            out[key] = val
        elif part:
            out.setdefault('tags', '')
            out['tags'] = f"{out['tags']}|{part}" if out['tags'] else part
    return out


def main() -> None:
    morph_path = raw_path('corpus/quran-morphology.txt')
    ensure_file_exists(morph_path)
    wbw = _load_json(processed_path('wbw.json'))

    grouped: dict[tuple[str, str, str], list[dict]] = defaultdict(list)
    with open(morph_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            loc, ar, pos, feats = line.split('\t', 3)
            surah, ayah, word, seg = loc.split(':')
            grouped[(surah, ayah, word)].append({
                'segment': int(seg),
                'ar': ar,
                'pos': pos,
                'features': _parse_feats(feats),
                'feature_str': feats,
            })

    ayahs: dict[str, dict] = {}
    for (surah_s, ayah_s, word_s), segments in grouped.items():
        surah, ayah, word_pos = int(surah_s), int(ayah_s), int(word_s)
        key = f'{surah}|{ayah}'
        wbw_words = wbw.get(key, [])
        wbw_word = next((w for w in wbw_words if str(w.get('position')) == word_s), {})
        segments.sort(key=lambda x: x['segment'])
        for seg in segments:
            feats = seg['features']
            seg['lemma'] = feats.get('LEM')
            seg['root'] = feats.get('ROOT')
            fstr = seg['feature_str']
            if 'PREF' in fstr:
                role = 'prefix'
            elif 'SUFF' in fstr:
                role = 'suffix'
            elif seg['pos'] == 'P':
                role = 'particle'
            else:
                role = 'stem'
            seg['role'] = role

        entry = ayahs.setdefault(key, {
            'surah': surah,
            'ayah': ayah,
            'ref': f'{surah}:{ayah}',
            'corpus_treebank_url': (
                f'https://corpus.quran.com/treebank.jsp?chapter={surah}&verse={ayah}'
            ),
            'words': [],
        })
        entry['words'].append({
            'position': word_pos,
            'ar': wbw_word.get('ar', ''),
            'id': wbw_word.get('id', ''),
            'en': wbw_word.get('en', ''),
            'translit': wbw_word.get('translit', ''),
            'segments': segments,
        })

    for entry in ayahs.values():
        entry['words'].sort(key=lambda w: w['position'])

    out_dir = processed_path('treebank')
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, 'ayahs.json')
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(ayahs, f, ensure_ascii=False, separators=(',', ':'))

    meta = {
        'source': 'Quranic Arabic Corpus morphology segments (local)',
        'syntax_note': (
            'Segment trees from morphology; full dependency syntax on corpus.quran.com'
        ),
        'ayah_count': len(ayahs),
        'attribution': 'https://corpus.quran.com',
    }
    meta_path = os.path.join(out_dir, 'meta.json')
    with open(meta_path, 'w', encoding='utf-8') as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print(f'wrote {out_path} ({len(ayahs):,} ayahs)')


if __name__ == '__main__':
    main()
