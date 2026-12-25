from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from quran.data import QuranStore

_DIR = Path(__file__).resolve().parents[1] / 'processed'
TAFSIR_IDS = ('jalalayn', 'muntakhab', 'mukhtashar', 'saadi')
_PAPER_FIELDS = ('id', 'title', 'authors', 'year', 'journal', 'issue', 'url', 'review_notes')
# words shown around the switched word(s)
_BEFORE, _AFTER = 10, 5


def _load(name: str) -> Any:
    return json.loads((_DIR / name).read_text(encoding='utf-8'))


def _covers(ref: str, surah: int, ayah: int) -> bool:
    """True when '24:35' or '3:190-191' includes surah:ayah."""
    s, ayahs = ref.split(':')
    first, _, last = ayahs.partition('-')
    return int(s) == surah and int(first) <= ayah <= int(last or first)


def excerpt(quran: QuranStore, ref: str, positions: set[int]) -> dict:
    """The part of an ayah around the given word positions, as word-by-word text."""
    surah, ayah = map(int, ref.split(':'))
    words = quran.get_wbw(surah, ayah) or []
    first, last = min(positions) - _BEFORE, max(positions) + _AFTER
    return {
        'surah': surah,
        'ayah': ayah,
        'ref': ref,
        'cut_start': first > 1,
        'cut_end': last < len(words),
        'words': [
            {'ar': w['ar'], 'id': w['id'], 'hit': w['position'] in positions}
            for w in words if first <= w['position'] <= last
        ],
    }


class StudyStore:
    """What tafsirs, papers and near-identical ayahs say about one ayah."""

    def __init__(self, quran: QuranStore) -> None:
        self._quran = quran
        self._tafsirs: list[dict] | None = None
        self._papers: dict[str, dict] = {}
        self._claims: dict[str, dict] = {}
        self._claims_by_ayah: dict[str, list[str]] = {}
        self._comparisons: list[dict] = []
        self._switches: dict[str, dict] = {}
        self._switches_by_ayah: dict[str, list[str]] = {}
        self._books: dict[str, dict] = {}
        self._oaths: dict[str, dict] = {}
        self._oaths_by_ayah: dict[str, list[str]] = {}
        self._oath_patterns: list[dict] = []

    def _ensure(self) -> None:
        if self._tafsirs is not None:
            return
        papers = _load('papers/papers.json')
        self._papers = {p['id']: p for p in papers['papers']}
        checks = _load('papers/checks.json')
        for paper in papers['papers']:
            for claim in paper['claims']:
                claim['check'] = checks.get(claim['id'])
            meta = {k: paper[k] for k in _PAPER_FIELDS}
            for claim in paper['claims']:
                self._claims[claim['id']] = {**claim, 'paper': meta}
        self._comparisons = papers['comparisons']
        self._claims_by_ayah = _load('papers/by_ayah.json')
        switches = _load('switches/switches.json')
        self._switches = {s['id']: s for s in switches['switches']}
        self._books = {b['id']: b for b in switches['books']}
        self._switches_by_ayah = _load('switches/by_ayah.json')
        oaths = _load('oaths/oaths.json')
        self._oaths = {o['id']: o for o in oaths['oaths']}
        self._oath_patterns = oaths['patterns']
        self._oaths_by_ayah = _load('oaths/by_ayah.json')
        self._tafsirs = [_load(f'tafsir/{t}.json') for t in TAFSIR_IDS]

    def tafsirs(self, surah: int, ayah: int) -> list[dict]:
        self._ensure()
        key = f'{surah}:{ayah}'
        return [
            {
                **{k: t[k] for k in ('id', 'title', 'author', 'source', 'url', 'version')},
                'inferred': key in t['inferred'],
                'entries': [t['entries'][i] for i in t['by_ayah'][key]],
            }
            for t in self._tafsirs or []
        ]

    def search_tafsir(self, query: str, source: str = 'all') -> list[dict]:
        """Tafsir passages that contain the query, with the text around the first hit."""
        self._ensure()
        q = query.strip().casefold()
        hits = []
        for t in self._tafsirs or []:
            if source not in ('all', t['id']):
                continue
            for e in t['entries']:
                at = e['text'].casefold().find(q)
                if at < 0:
                    continue
                start, end = max(at - 120, 0), at + len(q) + 180
                hits.append({
                    'ref': f"{e['surah']}:{e['from']}" + (f"-{e['to']}" if e['to'] != e['from'] else ''),
                    'source': t['id'],
                    'title': t['title'],
                    'snippet': ('…' if start else '') + e['text'][start:end] + ('…' if end < len(e['text']) else ''),
                })
        return hits

    def all_papers(self) -> list[dict]:
        """Every paper with all its claims."""
        self._ensure()
        return list(self._papers.values())

    def all_comparisons(self) -> list[dict]:
        """Our notes that put claims of several papers side by side."""
        self._ensure()
        return self._comparisons

    def all_switches(self) -> list[dict]:
        self._ensure()
        return list(self._switches.values())

    def sources(self) -> dict:
        """Where the tafsirs and the classical books on word switches come from."""
        self._ensure()
        return {
            'tafsirs': [{k: t[k] for k in ('id', 'title', 'author', 'source', 'url', 'version')} for t in self._tafsirs or []],
            'switch_books': list(self._books.values()),
        }

    def papers(self, surah: int, ayah: int) -> dict:
        """Papers with their claims about the ayah, plus our comparisons that touch it."""
        self._ensure()
        papers: dict[str, dict] = {}
        for claim_id in self._claims_by_ayah.get(f'{surah}:{ayah}', []):
            claim = dict(self._claims[claim_id])
            paper = claim.pop('paper')
            papers.setdefault(paper['id'], {**paper, 'claims': []})['claims'].append(claim)
        return {
            'papers': list(papers.values()),
            'comparisons': [
                {'topic': c['topic'], 'note': c['note']}
                for c in self._comparisons
                if any(_covers(ref, surah, ayah) for ref in c['ayahs'])
            ],
        }

    def findings(self, surah: int, ayah: int) -> dict:
        """Paper findings, our comparisons, word switches and oaths for the ayah."""
        return {
            **self.papers(surah, ayah),
            'switches': self.switches(surah, ayah),
            'oaths': self.oaths(surah, ayah),
        }

    def oaths(self, surah: int, ayah: int) -> list[dict]:
        self._ensure()
        return [self._oath(i) for i in self._oaths_by_ayah.get(f'{surah}:{ayah}', [])]

    def all_oaths(self) -> dict:
        """Every oath, and our notes that hold across several of them."""
        self._ensure()
        return {
            'patterns': [p['text'] for p in self._oath_patterns],
            'oaths': [self._oath(i) for i in self._oaths],
        }

    def _oath(self, oath_id: str) -> dict:
        oath = self._oaths[oath_id]
        return {
            **oath,
            'tafsir': self._titled(oath['tafsir']),
            'patterns': [p['text'] for p in self._oath_patterns if oath_id in p['oaths']],
        }

    def _titled(self, quotes: list[dict]) -> list[dict]:
        titles = {t['id']: t['title'] for t in self._tafsirs or []}
        return [{**q, 'title': titles[q['id']]} for q in quotes]

    def switches(self, surah: int, ayah: int) -> list[dict]:
        self._ensure()
        out = []
        for switch_id in self._switches_by_ayah.get(f'{surah}:{ayah}', []):
            s = self._switches[switch_id]
            out.append({
                **s,
                'ayahs': [excerpt(self._quran, a['ref'], {w['pos'] for w in a['words']}) for a in s['ayahs']],
                'tafsir': self._titled(s['tafsir']),
                'books': [{**b, 'book': self._books[b['id']]} for b in s.get('books', [])],
                'papers': [self._claims[c] for c in s['papers']],
            })
        return out
