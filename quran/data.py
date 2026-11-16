import json
import os
import re
import sys
from typing import Any, Iterator

_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def _processed(name: str) -> str:
    return os.path.join(_ROOT, 'processed', name)


def _load_lines(path: str) -> list[str]:
    if not os.path.isfile(path):
        print(f'missing data file: {path}', file=sys.stderr)
        print('run scripts/ to build processed data (see info.md)', file=sys.stderr)
        sys.exit(1)
    with open(path, encoding='utf-8') as f:
        return f.read().splitlines()


def _load_json(path: str) -> Any:
    if not os.path.isfile(path):
        print(f'missing data file: {path}', file=sys.stderr)
        print('run scripts/ to build processed data (see info.md)', file=sys.stderr)
        sys.exit(1)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def parse_ref(text: str) -> tuple[int, int]:
    """Parse surah:ayah reference (also accepts surah ayah)."""
    text = text.strip().replace(':', ' ')
    parts = text.split()
    if len(parts) != 2:
        raise ValueError(f'expected surah:ayah, got "{text}"')
    surah, ayah = int(parts[0]), int(parts[1])
    if surah < 1 or surah > 114:
        raise ValueError(f'surah must be 1–114, got {surah}')
    if ayah < 1:
        raise ValueError(f'ayah must be >= 1, got {ayah}')
    return surah, ayah


def ayah_key(surah: int, ayah: int) -> str:
    return f'{surah}|{ayah}'


class QuranStore:
    def __init__(self) -> None:
        self._quran: dict[str, dict[str, dict]] = _load_json(_processed('quran.json'))
        self._wbw: dict[str, list[dict]] = _load_json(_processed('wbw.json'))
        self._translit_my: dict[tuple[int, int], str] = {}
        self._translit_en: dict[tuple[int, int], str] = {}
        self._load_translit_my()
        self._load_translit_en()

    def _load_translit_my(self) -> None:
        for line in _load_lines(_processed('uthmani_my.txt')):
            parts = line.split('|', 2)
            if len(parts) < 3:
                continue
            self._translit_my[(int(parts[0]), int(parts[1]))] = parts[2]

    def _load_translit_en(self) -> None:
        for line in _load_lines(_processed('translit_en.txt')):
            parts = line.split('|', 2)
            if len(parts) < 3:
                continue
            self._translit_en[(int(parts[0]), int(parts[1]))] = parts[2]

    def iter_my_translit(self) -> Iterator[tuple[tuple[int, int], str]]:
        for key, text in self._translit_my.items():
            yield key, text

    def iter_arabic(self) -> Iterator[tuple[tuple[int, int], str]]:
        for surah_s, ayahs in self._quran.items():
            surah = int(surah_s)
            for ayah_s, data in ayahs.items():
                text = data.get('text') or ''
                if text:
                    yield (surah, int(ayah_s)), text

    def iter_en_translit(self) -> Iterator[tuple[tuple[int, int], str]]:
        for key, text in self._translit_en.items():
            yield key, text

    def iter_wbw_translit(self) -> Iterator[tuple[int, int, str]]:
        for key, words in self._wbw.items():
            surah_s, ayah_s = key.split('|', 1)
            surah, ayah = int(surah_s), int(ayah_s)
            for word in words:
                translit = word.get('translit') or ''
                if translit:
                    yield surah, ayah, translit

    def iter_id_translation(self) -> Iterator[tuple[tuple[int, int], str]]:
        for surah_s, ayahs in self._quran.items():
            surah = int(surah_s)
            for ayah_s, data in ayahs.items():
                text = data.get('id') or ''
                if text:
                    yield (surah, int(ayah_s)), text

    def iter_wbw_id(self) -> Iterator[tuple[int, int, str]]:
        for key, words in self._wbw.items():
            surah_s, ayah_s = key.split('|', 1)
            surah, ayah = int(surah_s), int(ayah_s)
            for word in words:
                gloss = word.get('id') or ''
                if gloss:
                    yield surah, ayah, gloss

    def get_ayah(self, surah: int, ayah: int) -> dict | None:
        surah_data = self._quran.get(str(surah))
        if not surah_data:
            return None
        return surah_data.get(str(ayah))

    def get_wbw(self, surah: int, ayah: int) -> list[dict] | None:
        words = self._wbw.get(ayah_key(surah, ayah))
        return words if words else None

    def get_translit(self, surah: int, ayah: int) -> str:
        return self._translit_my.get((surah, ayah), '')

    def get_translit_en(self, surah: int, ayah: int) -> str:
        return self._translit_en.get((surah, ayah), '')

    def ayah_count(self, surah: int) -> int:
        surah_data = self._quran.get(str(surah))
        return len(surah_data) if surah_data else 0

