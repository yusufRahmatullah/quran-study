"""Build the Quran <-> Hadith cross-reference from explicit ayah citations.

Scans every hadith's Indonesian text (`processed/hadith/books/*.json`) for
citations such as `(Qs. Albaqarah 187)`, `(Qs. Al Maidah: 44-47)` or
`surat Al-Baqarah ayat 255`, resolves the surah name to a number, and writes
`processed/hadith/xref.json`.

Rules:
  * The surah NAME wins. A numeric prefix (`Al Hasyr 99: 5`) is only used to
    flag a conflict; it never decides the surah.
  * Ayah numbers are validated against the real ayah count of the surah.
  * Names that cannot be resolved are NOT guessed. They are printed with a
    count so you can add them to ALIASES and re-run until the list is empty
    (or only a long tail of singletons is left).

Usage:
    python scripts/build_hadith_xref.py             # build + report
    python scripts/build_hadith_xref.py --no-write  # report only
    python scripts/build_hadith_xref.py --limit 80  # show more rows per report
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from collections import Counter, defaultdict

_dir = os.path.dirname(os.path.realpath(__file__))
_root = os.path.dirname(_dir)
for _p in (_dir, _root):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from base import processed_path
from quran.surahs import NAMES

# --------------------------------------------------------------------------
# Name mapping
# --------------------------------------------------------------------------

# alias (any spelling) -> surah number. Keys go through `norm()`, so only the
# letters matter: case, spaces, hyphens, apostrophes and doubled vowels are
# ignored. Add one line per unresolved name reported by the script.
ALIASES: dict[str, int] = {
    # 2-4
    'Baqoroh': 2,
    'Alu Imran': 3, 'Ali lmran': 3, 'Ali Imaran': 3,
    'Qn-Nisa': 4,
    # 9
    'Taubah': 9,
    # 18
    'Kahfi': 18, 'AI Kahfi': 18,
    # 20
    'Thaha': 20, 'Toha': 20, 'Thoha': 20,
    # 22
    'Haj': 22,
    # 23
    'Mukminun': 23,
    # 26
    'Syuara': 26, 'Asy Syuara': 26, 'As Syuara': 26,
    # 28
    'Qashash': 28, 'Qashsash': 28,
    # 32
    'Sajadah': 32,
    # 35
    'Fathir': 35,
    # 37
    'Shaffat': 37, 'Asy Syaffat': 37, 'Asf Shaffat': 37,
    # 38
    'Shad': 38,
    # 39
    'Zummar': 39,
    # 41
    'Fushshilat': 41,
    # 42
    'Asy Syura': 42, 'Syura': 42,
    # 44
    'Adl Dlukhan': 44,
    # 51
    'Dzariyat': 51, 'Adz Dzariyat': 51,
    # 52
    'Thur': 52,
    # 54
    'Qomar': 54,
    # 58
    'Mujadalah': 58,
    # 59
    'Hasyr': 59,
    # 61
    'Shaf': 61,
    # 62
    'Jumah': 62,
    # 65
    'Thalaq': 65, 'Thallaq': 65,
    # 72
    'Jin': 72,
    # 73
    'Muzammil': 73, 'Muzzamil': 73,
    # 74
    'Mudatstsir': 74, 'Mudatsir': 74,
    # 82
    'Infithar': 82,
    # 83
    'Muthaffifin': 83, 'Muthafifin': 83, 'Muthaffifirn': 83,
    # 84
    'Insyiqaq': 84,
    # 88
    'Ghasyiyah': 88,
    # 92
    'Lail': 92,
    # 93
    'Dhuha': 93, 'Adl Dluha': 93,
    # 102
    'Takatsur': 102,
    # 111
    'Lahab': 111,
    # 112
    'Ikhlash': 112,
    # round 2
    'Radu': 13,
    'Nafal': 8,
    'Shafat': 37,
    'Fushilat': 41,
    'Zukhrf': 43,
    'Nnajm': 53,
    'Shaff': 61,
    'Insyiqa': 84,
    'Syams': 91, 'Asysyams': 91,
    'Qadar': 97,
    'Kautsar': 108,
    'At-Takwir atau surat ke': 81,
}

# (hadith ref, normalized name, ayah as written) -> (surah, ayah) to use instead.
# Only for citations where the source text is wrong and the quoted ayah text
# in the hadith was checked against processed/quran.json.
OVERRIDES: dict[tuple[str, str, int], tuple[int, int]] = {
    ('abu-daud:4362', 'asysyura', 224): (26, 224),   # penyair-penyair ... = Asy-Syu'ara
    ('abu-daud:4362', 'asysyura', 227): (26, 227),
    ('ahmad:91', 'alanfal', 80): (9, 80),             # tujuh puluh kali = At-Tawbah 80
    ('bukhari:884', 'aljumuah', 12): (62, 11),        # source counts one ayah too many
    ('bukhari:1917', 'aljumuah', 12): (62, 11),
    ('bukhari:1922', 'aljumuah', 12): (62, 11),
    ('bukhari:6424', 'luqman', 82): (6, 82),          # tidak mencampuradukkan iman = Al-An'am 82
    ('nasai:5550', 'alhasyr', 36): (33, 36),          # tidaklah patut bagi laki-laki mukmin = Al-Ahzab 36
}

_ARTICLES = ('adh', 'ath', 'ash', 'ats', 'al', 'an', 'ar', 'as', 'at', 'ad', 'az')


def norm(name: str) -> str:
    """Letters only, lowercase, runs of the same vowel collapsed."""
    s = re.sub(r'[^a-z]', '', name.lower())
    return re.sub(r'([aeiou])\1+', r'\1', s)


def _key_variants(key: str) -> list[str]:
    out = [key]
    for art in _ARTICLES:
        if key.startswith(art) and len(key) > len(art) + 1:
            out.append(key[len(art):])
    return out


def build_name_index() -> tuple[dict[str, int], list[str]]:
    """Map every normalized spelling to a surah number.

    Returns (index, notes). A key claimed by two different surahs is dropped
    and reported in notes, so it surfaces as "unresolved" instead of being
    silently wrong.
    """
    claims: dict[str, set[int]] = defaultdict(set)
    for i, nm in enumerate(NAMES, start=1):
        for k in _key_variants(norm(nm)):
            claims[k].add(i)
    for alias, num in ALIASES.items():
        for k in _key_variants(norm(alias)):
            claims[k].add(num)

    index: dict[str, int] = {}
    notes: list[str] = []
    for k, nums in claims.items():
        if len(nums) == 1:
            index[k] = next(iter(nums))
        else:
            notes.append(f'ambiguous key {k!r} -> surahs {sorted(nums)} (dropped)')
    # Full normalized forms from ALIASES / NAMES always win over a stripped
    # form that happens to collide.
    for alias, num in ALIASES.items():
        index[norm(alias)] = num
    for i, nm in enumerate(NAMES, start=1):
        index.setdefault(norm(nm), i)
    return index, notes


def resolve(name: str, index: dict[str, int]) -> int | None:
    for k in _key_variants(norm(name)):
        if k in index:
            return index[k]
    return None


# --------------------------------------------------------------------------
# Citation parsing
# --------------------------------------------------------------------------

_NAME = r"([A-Za-z][A-Za-z`'’\-\. ]{1,39}?)"
_TAIL = (
    r"[\s,;:/]*"
    r"(?:\(?\s*(\d{1,3})\s*\)?\s*[:/]\s*)?"   # optional surah-number prefix: 99: / (8):
    r"(?:ayat[\s,;:]*)?(\d{1,3})"            # ayah
    r"(?:\s*[-–]\s*(\d{1,3}))?"                # optional range end
)
_QS_RE = re.compile(r"\bQ\.?\s?S\.?\s*" + _NAME + _TAIL, re.IGNORECASE)
_QS_NUM_RE = re.compile(
    r"\bQ\.?\s?S\.?\s*(\d{1,3})\s*[:/]\s*(\d{1,3})(?:\s*[-–]\s*(\d{1,3}))?",
    re.IGNORECASE,
)
_NAME_NOISE_RE = re.compile(r"^(?:(?:q\.?\s?s\.?|surat|surah)\s+)+", re.IGNORECASE)
_SURAT_RE = re.compile(
    r"\b(?:surat|surah)\s+" + _NAME + r"[\s,;:]*(?:ayat|ayah)\s*(\d{1,3})"
    r"(?:\s*[-–]\s*(\d{1,3}))?",
    re.IGNORECASE,
)


def parse_citations(text: str):
    """Yield (kind, raw_name, prefix, ayah, ayah_end, matched_text).

    kind 'num' = bare `QS. 72: 1`; raw_name is empty and prefix is the surah.
    """
    for m in _QS_NUM_RE.finditer(text):
        yield ('num', '', m.group(1), m.group(2), m.group(3), m.group(0))
    for m in _QS_RE.finditer(text):
        raw = _NAME_NOISE_RE.sub('', m.group(1).strip(' .'))
        yield ('qs', raw, m.group(2), m.group(3), m.group(4), m.group(0))
    for m in _SURAT_RE.finditer(text):
        raw = _NAME_NOISE_RE.sub('', m.group(1).strip(' .'))
        yield ('surat', raw, None, m.group(2), m.group(3), m.group(0))


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--no-write', action='store_true', help='report only, do not write xref.json')
    ap.add_argument('--limit', type=int, default=40, help='rows per report section')
    args = ap.parse_args()

    quran = json.load(open(processed_path('quran.json'), encoding='utf-8'))
    ayah_count = {int(s): len(a) for s, a in quran.items()}

    index, notes = build_name_index()

    unknown: Counter[str] = Counter()
    unknown_hint: dict[str, Counter[str]] = defaultdict(Counter)
    unknown_ex: dict[str, str] = {}
    conflicts: list[tuple] = []
    invalid: list[tuple] = []

    by_hadith: dict[str, list[dict]] = {}
    by_ayah: dict[str, list[list]] = defaultdict(list)
    total_cites = 0
    ok_cites = 0
    total_hadith = 0
    used_overrides: set[tuple[str, str, int]] = set()

    for path in sorted(glob.glob(processed_path('hadith/books/*.json'))):
        book = os.path.splitext(os.path.basename(path))[0]
        for row in json.load(open(path, encoding='utf-8')):
            total_hadith += 1
            num = int(row['number'])
            text = row.get('id', '') or ''
            seen: set[tuple[int, int, int]] = set()
            for kind, raw, prefix, a, ae, matched in parse_citations(text):
                total_cites += 1
                ref = f'{book}:{num}'
                if kind == 'num':
                    surah = int(prefix)
                    prefix = None
                    if not 1 <= surah <= 114:
                        invalid.append((ref, surah, int(a), int(a), 0, matched[:70]))
                        continue
                else:
                    surah = resolve(raw, index)
                if surah is not None and kind != 'num':
                    ov = OVERRIDES.get((ref, norm(raw), int(a)))
                    if ov:
                        used_overrides.add((ref, norm(raw), int(a)))
                        surah, a = ov[0], str(ov[1])
                        if ae:
                            ae = None
                if surah is None:
                    k = norm(raw)
                    unknown[k] += 1
                    unknown_ex.setdefault(k, f'{ref}  "{raw}"  ← {matched[:70]!r}')
                    if prefix:
                        unknown_hint[k][prefix] += 1
                    continue
                start = int(a)
                end = int(ae) if ae else start
                n = ayah_count[surah]
                if start < 1 or start > n or end < start or end > n:
                    invalid.append((ref, surah, start, end, n, matched[:70]))
                    continue
                if prefix and int(prefix) != surah:
                    conflicts.append((ref, surah, int(prefix), start, matched[:70]))
                sig = (surah, start, end)
                if sig in seen:
                    continue
                seen.add(sig)
                ok_cites += 1
                entry = {'s': surah, 'a': start}
                if end != start:
                    entry['ae'] = end
                by_hadith.setdefault(ref, []).append(entry)
                for x in range(start, end + 1):
                    by_ayah[f'{surah}:{x}'].append([book, num])

    # ---- report ----------------------------------------------------------
    sep = '-' * 60
    print(f'hadith scanned : {total_hadith}')
    print(f'citations found: {total_cites}')
    print(f'resolved       : {ok_cites}  (unique per hadith)')
    print(f'unresolved     : {sum(unknown.values())} cites / {len(unknown)} names')
    print(f'invalid ayah   : {len(invalid)}')
    print(f'prefix conflict: {len(conflicts)}')
    print(f'hadith linked  : {len(by_hadith)}   ayahs linked: {len(by_ayah)}')
    print(f'overrides used : {len(used_overrides)}/{len(OVERRIDES)}')
    for key in sorted(set(OVERRIDES) - used_overrides):
        print('NOTE unused override', key)
    for n in notes:
        print('NOTE', n)

    if unknown:
        print(f'\n{sep}\nUNRESOLVED NAMES (normalized key, count, prefix hint, example)\n{sep}')
        for k, c in unknown.most_common(args.limit):
            hint = ','.join(f'{p}x{n}' for p, n in unknown_hint[k].most_common(2)) or '-'
            print(f'{c:4d}  {k:<22} hint={hint:<10} {unknown_ex[k]}')
        if len(unknown) > args.limit:
            print(f'... {len(unknown) - args.limit} more (use --limit)')

    if conflicts:
        print(f'\n{sep}\nPREFIX CONFLICTS (name says surah X, prefix says Y; name used)\n{sep}')
        for ref, s, p, a, m in conflicts[: args.limit]:
            print(f'{ref:<18} name→{s}:{a}  prefix={p}  {m!r}')

    if invalid:
        print(f'\n{sep}\nINVALID AYAH (out of range for the resolved surah; skipped)\n{sep}')
        for ref, s, a, e, n, m in invalid[: args.limit]:
            print(f'{ref:<18} surah {s} has {n} ayahs, got {a}-{e}  {m!r}')

    if args.no_write:
        return
    out = {
        'meta': {
            'source': 'scripts/build_hadith_xref.py',
            'cites_resolved': ok_cites,
            'cites_unresolved': sum(unknown.values()),
        },
        'by_ayah': dict(by_ayah),
        'by_hadith': by_hadith,
    }
    path = processed_path('hadith/xref.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
    print(f'\nwrote {path}')


if __name__ == '__main__':
    main()
