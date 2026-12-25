import json
import os

from quran.ar_norm import has_arabic, normalize_ar
from quran.data import QuranStore
from quran.study_store import excerpt

_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), 'processed', 'thesaurus')
_EXAMPLES = 3


class ThesaurusStore:
    """Near-synonyms and root families of Quranic words, one entry per lemma."""

    def __init__(self, quran: QuranStore) -> None:
        self._quran = quran
        self._words: dict[str, dict] | None = None
        self._links: dict[str, list[tuple[str, dict]]] = {}
        self._by_root: dict[str, list[str]] = {}
        self._differences: dict[frozenset, dict] = {}  # two roots -> what the book says
        self._root_notes: dict[str, dict] = {}
        self._fields: dict[str, dict] = {}
        self.field_meta: dict = {}

    def _ensure(self) -> None:
        if self._words is not None:
            return
        with open(os.path.join(_DIR, 'words.json'), encoding='utf-8') as f:
            data = json.load(f)
        with open(os.path.join(_DIR, 'differences.json'), encoding='utf-8') as f:
            differences = json.load(f)
        for entry in differences['entries']:
            found = {'text': entry['text'], 'quote': entry['quote'], 'page': entry['page'], 'book': differences['book']}
            for roots in entry['roots']:
                self._differences[frozenset(roots)] = found
        with open(os.path.join(_DIR, 'roots.json'), encoding='utf-8') as f:
            notes = json.load(f)
        for entry in notes['entries']:
            self._root_notes[entry['root']] = {**entry, 'book': notes['book']}
        with open(os.path.join(_DIR, '..', 'fields', 'words.json'), encoding='utf-8') as f:
            fields = json.load(f)
        self._fields, self.field_meta = fields['words'], fields['meta']
        for link in data['links']:
            a, b = link['words']
            self._links.setdefault(a, []).append((b, link))
            self._links.setdefault(b, []).append((a, link))
        for word, entry in data['words'].items():
            self._by_root.setdefault(entry['root'], []).append(word)
        self._words = data['words']

    def _brief(self, word: str) -> dict:
        entry = self._words[word]
        return {
            'word': word,
            'root': entry['root'],
            'count': entry['count'],
            'meanings': [m['id'] for m in entry['meanings'][:3]],
        }

    def search(self, query: str, limit: int = 24) -> list[dict]:
        """Words by Arabic form, root, or Indonesian meaning."""
        self._ensure()
        hits = []
        if has_arabic(query):
            q = normalize_ar(query)
            for word, entry in self._words.items():
                form = normalize_ar(word)
                if q in (form, normalize_ar(entry['root'])):
                    hits.append((0, -entry['count'], word))
                elif q in form:
                    hits.append((1, -entry['count'], word))
        else:
            q = ' '.join(query.lower().split())
            for word, entry in self._words.items():
                counts = {m['id']: m['count'] for m in entry['meanings']}
                if q in counts:
                    hits.append((0, -counts[q], word))
                elif partial := [n for m, n in counts.items() if m.startswith(q)]:
                    hits.append((1, -max(partial), word))
        return [self._brief(word) for _, _, word in sorted(hits)[:limit]] if q else []

    def word(self, word: str) -> dict:
        """One word: its meanings with near-synonyms and examples, and its root family."""
        self._ensure()
        entry = self._words[word]
        links = self._links.get(word, [])
        meanings = []
        for m in entry['meanings']:
            meanings.append({
                'id': m['id'],
                'count': m['count'],
                'near': [self._near(word, other, link, m['id']) for other, link in links if m['id'] in link['meanings']],
                'examples': [excerpt(self._quran, ref, {pos}) for ref, pos in m['refs'][:_EXAMPLES]],
            })
        family = sorted(self._by_root[entry['root']], key=lambda w: -self._words[w]['count'])
        return {
            **self._brief(word),
            'root_note': self._root_notes.get(entry['root']),
            'meanings': meanings,
            'field': self.field(word),
            'family': [self._brief(w) for w in family if w != word],
        }

    def field(self, word: str) -> dict | None:
        """The words that keep this word company, and its neighbours by grammatical pattern."""
        self._ensure()
        entry = self._fields.get(word)
        if not entry:
            return None

        def other(row: dict) -> dict:
            known = self._words.get(row['word'])  # names such as Musa are not in the thesaurus
            return {**row, 'meanings': [m['id'] for m in known['meanings'][:2]] if known else None}

        return {
            'ayahs': entry['ayahs'],
            'companion_count': entry['companion_count'],
            'companions': [
                {**other(c), 'refs': [excerpt(self._quran, ref, {a, b}) for ref, a, b in c['refs'][:_EXAMPLES]]}
                for c in entry['companions']
            ],
            'phrases': {
                relation: [{**other(p), 'refs': [ref for ref, _ in p['refs']]} for p in rows]
                for relation, rows in entry['phrases'].items()
            },
        }

    def root_note(self, root: str) -> dict | None:
        """What al-Raghib says about a root, or None."""
        self._ensure()
        return self._root_notes.get(root)

    def difference(self, root_a: str, root_b: str) -> dict | None:
        """What al-Askari says about two roots, or None."""
        self._ensure()
        return self._differences.get(frozenset((root_a, root_b)))

    def notes(self, query: str = '') -> dict:
        """Differences and root notes whose roots or text match; all of them when empty."""
        self._ensure()
        q = normalize_ar(query) if has_arabic(query) else query.strip().lower()

        def match(roots, note: dict) -> bool:
            if has_arabic(query):
                return q in [normalize_ar(r) for r in roots]
            return q in note['text'].lower()

        return {
            'differences': [{'roots': sorted(k), **n} for k, n in self._differences.items() if match(k, n)],
            'root_notes': [n for r, n in self._root_notes.items() if match([r], n)],
        }

    def _near(self, word: str, other: str, link: dict, meaning: str) -> dict:
        flip = link['words'][0] != word
        return {
            **self._brief(other),
            'meaning_count': next(m['count'] for m in self._words[other]['meanings'] if m['id'] == meaning),
            'strong': link['strong'],
            'share': link['share'],
            'difference': self._differences.get(frozenset((self._words[word]['root'], self._words[other]['root']))),
            'root_note': self._root_notes.get(self._words[other]['root']),
            'together_count': link['together_count'],
            'together': [
                {**excerpt(self._quran, ref, {a, b}), 'other': a if flip else b}
                for ref, a, b in link['together']
            ],
        }
