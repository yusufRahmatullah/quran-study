"""The thesaurus must link known near-synonyms and keep unrelated words apart.

Usage:
    python -m unittest discover tests
"""

import asyncio
import json
import unittest

from quran.data import QuranStore
from quran.thesaurus_store import ThesaurusStore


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


class WordByWordTest(unittest.TestCase):
    def test_words_carry_root_and_lemma(self) -> None:
        from quran.web.app import api_wbw

        words = json.loads(asyncio.run(api_wbw(22, 46)).body)['words']
        self.assertEqual((words[-1]['root'], words[-1]['lemma']), ('صدر', 'صَدْر'))


if __name__ == '__main__':
    unittest.main()
