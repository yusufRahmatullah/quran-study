"""The thesaurus must link known near-synonyms and keep unrelated words apart.

Usage:
    python -m unittest discover tests
"""

import asyncio
import csv
import json
import unittest

from quran.data import QuranStore
from quran.thesaurus_store import _DIR, ThesaurusStore

COUNTS = _DIR + '/counts.csv'


class ThesaurusTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.store = ThesaurusStore(QuranStore())

    def near(self, word: str) -> dict[str, dict]:
        return {n['word']: n for m in self.store.word(word)['meanings'] for n in m['near']}

    def test_known_pairs(self) -> None:
        for a, b in (('خافَ', 'خَشِيَ'), ('قَلْب', 'فُؤاد'), ('سَبِيل', 'طَرِيق'), ('سَنَة', 'عام')):
            self.assertIn(b, self.near(a))
            self.assertIn(a, self.near(b))

    def test_unrelated_words(self) -> None:
        self.assertNotIn('أَبْصَرَ', self.near('سَمِعَ'))
        self.assertNotIn('عَلِمَ', self.near('يَجْهَلُ'))  # "tidak mengetahui" is not "mengetahui"

    def test_both_in_one_ayah(self) -> None:
        together = self.near('سَنَة')['عام']['together'][0]
        self.assertEqual(together['ref'], '29:14')
        self.assertEqual(sum(w['hit'] for w in together['words']), 2)

    def test_search(self) -> None:
        for query in ('takut', 'خوف', 'خاف'):
            self.assertIn('خافَ', [w['word'] for w in self.store.search(query)])
        self.assertEqual(self.store.search(''), [])

    def test_differences_belong_to_linked_words(self) -> None:
        self.store._ensure()
        words, links = self.store._words, self.store._links
        linked = {frozenset((words[a]['root'], words[b]['root'])) for a in links for b, _ in links[a]}
        self.assertLessEqual(self.store._differences.keys(), linked)
        self.assertEqual(self.near('خافَ')['خَشِيَ']['difference']['page'], 241)
        self.assertIsNone(self.near('قَلْب')['فُؤاد']['difference'])

    def test_root_notes_belong_to_known_roots(self) -> None:
        self.store._ensure()
        self.assertLessEqual(self.store._root_notes.keys(), self.store._by_root.keys())
        self.assertEqual(self.near('قَلْب')['فُؤاد']['root_note']['page'], 646)

    def test_field(self) -> None:
        field = self.store.word('قَلْب')['field']
        sick = next(c for c in field['companions'] if c['word'] == 'مَرَض')
        self.assertEqual(sick['together'], 12)
        self.assertGreater(sick['times_chance'], 20)
        self.assertEqual(self.store.word('إِنفاق')['field']['companions'], [])  # occurs once

    def test_field_words_are_real(self) -> None:
        from quran.corpus_store import CorpusStore

        self.store._ensure()
        corpus = CorpusStore()
        for word in ('قَلْب', 'بَحْر', 'إِنس'):
            for c in self.store._fields[word]['companions']:
                shared = {f'{s}:{a}' for s, a in corpus.ayahs_with([], [word, c['word']])}
                self.assertLessEqual({ref for ref, _, _ in c['refs']}, shared)
                self.assertGreaterEqual(len(shared), c['together'])

    def test_counts_match_the_graph(self) -> None:
        self.store._ensure()
        with open(COUNTS, encoding='utf-8') as f:
            rows = {row['word']: row for row in csv.DictReader(f)}
        self.assertEqual(rows.keys(), self.store._words.keys())
        for word in ('خافَ', 'قَلْب', 'أَخَذَ', 'صَدْر'):
            data = self.store.word(word)
            meanings = [m for m in data['meanings'] if m['near']]
            near = {n['word'] for m in meanings for n in m['near']}
            family = len(data['family'])
            self.assertEqual(
                [int(rows[word][k]) for k in ('branch_1', 'branch_2', 'meanings', 'near_synonyms', 'same_root')],
                [len(meanings) + bool(family), len(near) + family, len(meanings), len(near), family],
            )


class WordByWordTest(unittest.TestCase):
    def test_words_carry_root_and_lemma(self) -> None:
        from quran.web.app import api_wbw

        words = json.loads(asyncio.run(api_wbw(22, 46)).body)['words']
        self.assertEqual((words[-1]['root'], words[-1]['lemma']), ('صدر', 'صَدْر'))


if __name__ == '__main__':
    unittest.main()
