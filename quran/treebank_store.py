"""Per-ayah morphology tree data."""

from __future__ import annotations

import json
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def _treebank_path(name: str) -> str:
    return os.path.join(_ROOT, 'processed', 'treebank', name)


def _load_json(path: str) -> dict:
    if not os.path.isfile(path):
        print(f'missing treebank file: {path}', file=sys.stderr)
        print('run scripts/build_treebank.py', file=sys.stderr)
        sys.exit(1)
    with open(path, encoding='utf-8') as f:
        return json.load(f)


class TreebankStore:
    def __init__(self) -> None:
        self._meta: dict | None = None
        self._ayahs: dict | None = None

    def available(self) -> bool:
        return os.path.isfile(_treebank_path('ayahs.json'))

    def _ensure(self) -> None:
        if self._ayahs is not None:
            return
        self._ayahs = _load_json(_treebank_path('ayahs.json'))
        meta_path = _treebank_path('meta.json')
        self._meta = _load_json(meta_path) if os.path.isfile(meta_path) else {}

    def meta(self) -> dict:
        self._ensure()
        assert self._meta is not None
        return self._meta

    def for_ayah(self, surah: int, ayah: int) -> dict | None:
        self._ensure()
        assert self._ayahs is not None
        return self._ayahs.get(f'{surah}|{ayah}')
